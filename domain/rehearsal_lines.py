"""Control same-troupe rehearsal tracks and reachable shoe pickup shelves."""
from runtime.errors import BusinessError

from domain.input import boolean, choice, code, integer, require_row, transition, value

SURFACES={"marley","wood"}
SOLE_FOR={"marley":"split","wood":"suede"}


def troupe(conn,key):
    return require_row(conn.execute(
        "SELECT * FROM dance_troupes WHERE code=?",(key,),
    ).fetchone(),"Community dance troupe not found")


def track(conn,key):
    return require_row(conn.execute(
        "SELECT * FROM rehearsal_tracks WHERE code=?",(key,),
    ).fetchone(),"Requested rehearsal track not found")


def rack(conn,key):
    return require_row(conn.execute(
        "SELECT * FROM rehearsal_racks WHERE code=?",(key,),
    ).fetchone(),"Physical shoe tray shelf not found")


def create_track(conn,data):
    key=code(data,"track")
    owner=troupe(conn,code(data,"troupe"))
    room=code(data,"room")
    surface=choice(data,"surface",SURFACES)
    starts,ends=integer(data,"starts"),integer(data,"ends")
    if not 600<=ends-starts<=14400:
        raise BusinessError("Rehearsal must have a bounded ten-minute to four-hour room window")
    collision=conn.execute(
        """
        SELECT 1 FROM rehearsal_tracks WHERE room=? AND state<>'closed' AND starts<? AND ends>?
        """,(room,ends,starts),
    ).fetchone()
    if collision:
        raise BusinessError("This dance room already has an overlapping session")
    conn.execute("INSERT INTO rehearsal_tracks(code,troupe,room,surface,starts,ends,state) VALUES(?,?,?,?,?,?,'active')",
                 (key,owner["code"],room,surface,starts,ends))
    transition(conn,key,"rehearsal-opened",room)
    return track(conn,key)


def create_rack(conn,data):
    key=code(data,"rack")
    owner=troupe(conn,code(data,"troupe"))
    zone=code(data,"room")
    reachable=boolean(data,"reachable")
    conn.execute("INSERT INTO rehearsal_racks(code,troupe,room,reachable) VALUES(?,?,?,?)",
                 (key,owner["code"],zone,reachable))
    return rack(conn,key)


def always_open(record):
    if record["state"]!="active":
        raise BusinessError("Rehearsal is held or closed at the shoe desk")


def update_track(conn,data):
    entry=track(conn,code(data,"track"))
    prior=integer(data,"revision",minimum=1)
    if entry["revision"]!=prior:
        raise BusinessError("Rehearsal floor plan revision changed")
    if entry["state"]=="closed":
        raise BusinessError("Closed rehearsal stays archived")
    state=choice(data,"state",{"active","held","closed"})
    if state=="closed" and conn.execute(
        """
        SELECT 1 FROM shoe_loans l JOIN rehearsal_requests r ON r.code=l.request
        WHERE r.track=? AND l.state='borrowed' LIMIT 1
        """,(entry["code"],),
    ).fetchone():
        raise BusinessError("A rehearsal cannot close while a pair is still physically borrowed")
    conn.execute("UPDATE rehearsal_tracks SET state=?,revision=revision+1 WHERE code=?",(state,entry["code"]))
    if state=="closed":
        conn.execute("UPDATE rehearsal_requests SET state='cancelled' WHERE track=? AND state='matching'",
                     (entry["code"],))
    transition(conn,entry["code"],"rehearsal-state",state)
    return track(conn,entry["code"])


def reachable(conn,data):
    location=rack(conn,code(data,"rack"))
    if integer(data,"revision",minimum=1)!=location["revision"]:
        raise BusinessError("Pickup shelf was already changed")
    state=boolean(data,"reachable")
    conn.execute("UPDATE rehearsal_racks SET reachable=?,revision=revision+1 WHERE code=?",
                 (state,location["code"]))
    transition(conn,location["code"],"shelf-access",str(state))
    return rack(conn,location["code"])


def desk_access(record,place):
    return place["troupe"]==record["troupe"] and place["room"]==record["room"] and place["reachable"]


def calendar(conn,data):
    cohort=troupe(conn,code(data,"troupe"))
    now=integer(data,"as_of")
    upcoming=[dict(row) for row in conn.execute(
        """
        SELECT * FROM rehearsal_tracks WHERE troupe=? AND ends>=? ORDER BY starts,code LIMIT 60
        """,(cohort["code"],now),
    )]
    shelves=[dict(row) for row in conn.execute("SELECT * FROM rehearsal_racks WHERE troupe=? ORDER BY code",(cohort["code"],))]
    return {"troupe":cohort,"tracks":upcoming,"racks":shelves}


def shelf_path(conn,data):
    field=track(conn,code(data,"track"))
    socket=rack(conn,code(data,"rack"))
    return {"track":field["code"],"rack":socket["code"],"reachable":bool(desk_access(field,socket)),
            "expected_sole":SOLE_FOR[field["surface"]],"rehearsal_revision":field["revision"],
            "shelf_revision":socket["revision"],"room":socket["room"]}


def reservations(conn,data):
    field=track(conn,code(data,"track"))
    active=[dict(row) for row in conn.execute(
        """
        SELECT r.code,r.state,l.code AS loan,l.pair FROM rehearsal_requests r
        LEFT JOIN shoe_loans l ON l.request=r.code WHERE r.track=? ORDER BY r.opened,r.code
        """,(field["code"],),
    )]
    return {"track":field["code"],"active_pair_count":sum(row["state"]=="borrowed" for row in active),
            "reservation_rows":active}


def move_track(conn,data):
    current=track(conn,code(data,"track"))
    always_open(current)
    expected=integer(data,"revision",minimum=1)
    if expected!=current["revision"]:
        raise BusinessError("Rehearsal floor plan revision changed")
    destination=code(data,"room")
    surface=choice(data,"surface",SURFACES)
    running=reservations(conn,{"track":current["code"]})
    if running["active_pair_count"]:
        raise BusinessError("Collect physical pairs before changing the rehearsal room")
    clash=conn.execute(
        """
        SELECT 1 FROM rehearsal_tracks WHERE code<>? AND room=? AND state<>'closed'
        AND starts<? AND ends>? LIMIT 1
        """,(current["code"],destination,current["ends"],current["starts"]),
    ).fetchone()
    if clash:
        raise BusinessError("Alternate rehearsal room already hosts that window")
    conn.execute("UPDATE rehearsal_tracks SET room=?,surface=?,revision=revision+1 WHERE code=?",
                 (destination,surface,current["code"]))
    transition(conn,current["code"],"rehearsal-room-moved",destination)
    return track(conn,current["code"])
