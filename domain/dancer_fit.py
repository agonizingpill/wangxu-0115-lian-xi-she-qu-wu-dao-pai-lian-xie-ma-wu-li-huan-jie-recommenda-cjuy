"""Record physical left-right fit limits and permitted rehearsal preference evidence."""
from runtime.errors import BusinessError

from domain import rehearsal_lines, shoe_store
from domain.input import boolean, choice, code, integer, require_row, transition, value

TARGET_CLEARANCE=4
MAX_CLEARANCE=9
FIT_OUTCOMES={"accepted","tight","loose","unusable"}


def dancer(conn,key):
    return require_row(conn.execute("SELECT * FROM dancer_measurements WHERE code=?",(key,)).fetchone(),
                       "Dancer rehearsal fit profile not found")


def set_fit(conn,data):
    key=code(data,"dancer")
    team=rehearsal_lines.troupe(conn,code(data,"troupe"))
    version=integer(data,"revision")
    before=conn.execute("SELECT * FROM dancer_measurements WHERE code=?",(key,)).fetchone()
    if (before and before["troupe"]!=team["code"]) or version!=(before["revision"] if before else 0):
        raise BusinessError("Dancer measurements changed or belong to a different troupe")
    left=integer(data,"left_mm",minimum=120,maximum=340)
    right=integer(data,"right_mm",minimum=120,maximum=340)
    width=choice(data,"width",shoe_store.WIDTHS)
    preference=choice(data,"default_flex",shoe_store.FLEX)
    permission=boolean(data,"preferences_ok")
    name=value(data,"nickname",minimum=2)
    conn.execute(
        """
        INSERT INTO dancer_measurements VALUES(?,?,?,?,?,?,?,?,?)
        ON CONFLICT(code) DO UPDATE SET nickname=excluded.nickname,left_mm=excluded.left_mm,
         right_mm=excluded.right_mm,width=excluded.width,default_flex=excluded.default_flex,
         preferences_ok=excluded.preferences_ok,revision=excluded.revision
        """,(key,team["code"],name,left,right,width,preference,permission,version+1),
    )
    transition(conn,key,"dancer-fit-version",str(version+1))
    return dancer(conn,key)


def request(conn,key):
    return require_row(conn.execute("SELECT * FROM rehearsal_requests WHERE code=?",(key,)).fetchone(),
                       "Rehearsal shoe request not found")


def begin(conn,data):
    key=code(data,"request")
    individual=dancer(conn,code(data,"dancer"))
    session=rehearsal_lines.track(conn,code(data,"track"))
    rehearsal_lines.always_open(session)
    if individual["troupe"]!=session["troupe"]:
        raise BusinessError("Dancer and this rehearsal must belong to the same troupe")
    prior=integer(data,"opened")
    if not max(0,session["starts"]-3600)<=prior<session["ends"]:
        raise BusinessError("Open shoe matching within one hour before or during rehearsal")
    conn.execute("INSERT INTO rehearsal_requests VALUES(?,?,?,?,'matching')",
                 (key,individual["code"],session["code"],prior))
    transition(conn,key,"fit-request-opened",session["code"])
    return request(conn,key)


def require_open(conn,key):
    current=request(conn,key)
    if current["state"]!="matching":
        raise BusinessError("Only an open fit request can create a try-on or loan")
    look=dancer(conn,current["dancer"])
    section=rehearsal_lines.track(conn,current["track"])
    rehearsal_lines.always_open(section)
    return current,look,section


def fit_reason(profile,pair,reading):
    if pair["width"]!=profile["width"]:
        return "unsupported_width"
    gaps=[reading[side]-profile[side] for side in ("left_mm","right_mm")]
    if not all(1<=gap<=MAX_CLEARANCE for gap in gaps):
        return "length_outside_fit_window"
    return None


def fit_distance(profile,reading):
    return sum(abs(reading[side]-profile[side]-TARGET_CLEARANCE) for side in ("left_mm","right_mm"))


def trial(conn,key):
    return require_row(conn.execute("SELECT * FROM physical_fit_notes WHERE code=?",(key,)).fetchone(),
                       "Physical shoe try-on note not found")


def choices(conn,person,as_of):
    if not person["preferences_ok"]:
        return []
    return [dict(row) for row in conn.execute(
        """
        SELECT code,flex,observed,chosen FROM fit_feedback WHERE dancer=? AND observed<?
        ORDER BY observed DESC,code LIMIT 64
        """,(person["code"],as_of),
    )]


def feedback(conn,data):
    note=trial(conn,code(data,"trial"))
    case=request(conn,note["request"])
    visitor=dancer(conn,case["dancer"])
    if not visitor["preferences_ok"]:
        raise BusinessError("Dancer has not enabled learned fit preferences")
    current=shoe_store.pair(conn,note["pair"])
    touched=rehearsal_lines.rack(conn,current["rack"])
    if current["revision"]!=note["pair_revision"] or current["rack"]!=note["rack"] or not touched["reachable"]:
        raise BusinessError("Old physical shelf or fit version cannot teach a preference")
    moment=integer(data,"observed")
    if moment<note["observed"]:
        raise BusinessError("Feedback must follow an actual try-on")
    chosen=boolean(data,"chosen")
    if chosen and note["outcome"]!="accepted":
        raise BusinessError("A loose or tight physical try-on cannot train a positive fit")
    ref=code(data,"feedback")
    conn.execute("INSERT INTO fit_feedback VALUES(?,?,?,?,?,?)",
                 (ref,visitor["code"],current["flex"],moment,chosen,note["code"]))
    return {"feedback":ref,"trial":note["code"],"flex":current["flex"],"chosen":chosen}


def session_request(conn,data):
    current=request(conn,code(data,"request"))
    person=dancer(conn,current["dancer"])
    section=rehearsal_lines.track(conn,current["track"])
    trials=[dict(row) for row in conn.execute(
        "SELECT code,pair,rack,observed,outcome FROM physical_fit_notes WHERE request=? ORDER BY observed,code",
        (current["code"],),
    )]
    return {"request":current,"track":section["code"],"profile_revision":person["revision"],"trials":trials}


def withdraw(conn,data):
    current=request(conn,code(data,"request"))
    if current["state"]!="matching":
        raise BusinessError("A borrowed or completed shoe pair cannot be withdrawn by the matching desk")
    conn.execute("UPDATE rehearsal_requests SET state='cancelled' WHERE code=?",(current["code"],))
    transition(conn,current["code"],"fit-request-cancelled","before loan")
    return request(conn,current["code"])


def allowance_card(conn,data):
    person=dancer(conn,code(data,"dancer"))
    bounds=[]
    for side in ("left","right"):
        length=person[f"{side}_mm"]
        bounds.append({"side":side,"measured_mm":length,"minimum_shoe_mm":length+1,
                       "target_shoe_mm":length+TARGET_CLEARANCE,"maximum_shoe_mm":length+MAX_CLEARANCE})
    return {"dancer":person["code"],"fit_profile_version":person["revision"],
            "width":person["width"],"limits":bounds}
