"""Link one accepted, real same-room try-on to the actual pair checkout and return."""
from runtime.errors import BusinessError

from domain import dancer_fit, matching, rehearsal_lines, shoe_store
from domain.input import boolean, choice, code, integer, require_row, transition


def loan(conn,key):
    return require_row(conn.execute("SELECT * FROM shoe_loans WHERE code=?",(key,)).fetchone(),
                       "Rehearsal shoe loan not found")


def fit_pick(conn,data):
    current,profile,track=dancer_fit.require_open(conn,code(data,"request"))
    before=matching.offer(conn,code(data,"offer"))
    if before["request"]!=current["code"]:
        raise BusinessError("Try-on must follow a recommendation for this exact rehearsal request")
    now=integer(data,"observed")
    if not max(track["starts"]-1200,before["as_of"])<=now<track["ends"]:
        raise BusinessError("Try-on clock is outside the rehearsal fitting window")
    choice_pair=code(data,"pair")
    in_offer=next((item for item in before["options"] if item["pair"]==choice_pair),None)
    if in_offer is None:
        raise BusinessError("Pair was not offered in this same-room rehearsal")
    _,_,fresh=matching.assess(conn,current,profile,track,now)
    if fresh!=before["snapshot"]:
        raise BusinessError("Physical shoe fit or rack changed; refresh the recommendation")
    device=shoe_store.pair(conn,choice_pair)
    shoe_store.identify(device,data)
    rack=code(data,"rack")
    if rack!=device["rack"]:
        raise BusinessError("The try-on must cite the actual source rack")
    outcome=choice(data,"outcome",dancer_fit.FIT_OUTCOMES)
    fact=code(data,"note")
    conn.execute(
        "INSERT INTO physical_fit_notes VALUES(?,?,?,?,?,?,?,?,?)",
        (fact,current["code"],choice_pair,before["offer"],now,rack,device["revision"],in_offer["measurement"],outcome),
    )
    transition(conn,current["code"],"physical-try-on",fact)
    return dancer_fit.trial(conn,fact)


def collect(conn,data):
    identifier=code(data,"loan")
    evidence=dancer_fit.trial(conn,code(data,"note"))
    current,profile,track=dancer_fit.require_open(conn,evidence["request"])
    now=integer(data,"at")
    if not evidence["observed"]<=now<track["ends"]:
        raise BusinessError("Physical checkout must follow an accepted same-rehearsal try-on")
    physical=shoe_store.pair(conn,evidence["pair"])
    shoe_store.identify(physical,data)
    good=shoe_store.latest(conn,physical["pair"])
    place=rehearsal_lines.rack(conn,physical["rack"])
    before=matching.offer(conn,evidence["offer"])
    _,_,fresh=matching.assess(conn,current,profile,track,now)
    if before["snapshot"]!=fresh or not good or (physical["revision"],physical["rack"],good["code"])!=(
        evidence["pair_revision"],evidence["rack"],evidence["check_ref"],
    ):
        raise BusinessError("Shoe trial or room path changed before the real checkout")
    if not rehearsal_lines.desk_access(track,place):
        raise BusinessError("Current rehearsal location cannot collect this pair")
    latest=conn.execute(
        """
        SELECT code,outcome FROM physical_fit_notes WHERE request=? AND pair=?
        ORDER BY observed DESC,rowid DESC LIMIT 1
        """,(current["code"],physical["pair"]),
    ).fetchone()
    if evidence["outcome"]!="accepted" or latest["code"]!=evidence["code"]:
        raise BusinessError("A newer or unsuccessful actual trial hold prevents checkout")
    conn.execute("INSERT INTO shoe_loans VALUES(?,?,?,?,?,'borrowed')",
                 (identifier,current["code"],evidence["code"],physical["pair"],now))
    conn.execute("UPDATE rehearsal_shoes SET state='borrowed',revision=revision+1 WHERE pair=?",(physical["pair"],))
    conn.execute("UPDATE rehearsal_requests SET state='borrowed' WHERE code=?",(current["code"],))
    transition(conn,current["code"],"pair-collected",identifier)
    return loan(conn,identifier)


def return_pair(conn,data):
    current=loan(conn,code(data,"loan"))
    physical=shoe_store.pair(conn,current["pair"])
    shoe_store.identify(physical,data)
    moment=integer(data,"at")
    if current["state"]!="borrowed" or moment<current["handed_at"]:
        raise BusinessError("Return must follow an actual outstanding loan")
    proof=code(data,"receipt")
    clean=boolean(data,"clean")
    # A new sizing witness is required after every physical loan.
    condition="held"
    conn.execute("INSERT INTO shoe_returns VALUES(?,?,?,?,?)",(current["code"],proof,moment,clean,condition))
    conn.execute("UPDATE rehearsal_shoes SET state=?,revision=revision+1 WHERE pair=?",(condition,physical["pair"]))
    conn.execute("UPDATE shoe_loans SET state='returned' WHERE code=?",(current["code"],))
    conn.execute("UPDATE rehearsal_requests SET state='returned' WHERE code=?",(current["request"],))
    transition(conn,current["request"],"pair-returned",proof)
    return {"loan":current["code"],"pair":physical["pair"],"clean_reported":clean,"next_state":condition,"receipt":proof}


def paper(conn,data):
    current=loan(conn,code(data,"loan"))
    item=conn.execute("SELECT * FROM shoe_returns WHERE loan=?",(current["code"],)).fetchone()
    return {"loan":current,"try_on":dancer_fit.trial(conn,current["fit_note"]),"return":dict(item) if item else None}


def pending_returns(conn,data):
    track=rehearsal_lines.track(conn,code(data,"track"))
    rows=[dict(row) for row in conn.execute(
        """
        SELECT l.code,l.pair,l.handed_at,r.code AS request FROM shoe_loans l
        JOIN rehearsal_requests r ON r.code=l.request WHERE r.track=? AND l.state='borrowed'
        ORDER BY l.handed_at,l.code
        """,(track["code"],),
    )]
    clock=integer(data,"as_of")
    return {"track":track["code"],"still_out":rows,"late_returns":len(rows) if clock>track["ends"] else 0}


def tray_audit(conn,data):
    physical=shoe_store.pair(conn,code(data,"pair"))
    shelf=rehearsal_lines.rack(conn,physical["rack"])
    timeline=[dict(row) for row in conn.execute(
        """
        SELECT l.code,l.handed_at,l.state,l.request,r.receipt,r.clean,r.observed,r.tray_condition
        FROM shoe_loans l LEFT JOIN shoe_returns r ON r.loan=l.code WHERE l.pair=?
        ORDER BY l.handed_at DESC,l.code LIMIT 20
        """,(physical["pair"],),
    )]
    expectations=[]
    if physical["state"]=="held":
        expectations.append("needs_new_gauge_and_cleaning_witness")
    if not shelf["reachable"]:
        expectations.append("stored_at_inaccessible_rehearsal_shelf")
    if physical["state"]=="borrowed":
        expectations.append("check_pair_return_before_next_trial")
    return {"pair":physical["pair"],"physical_state":physical["state"],"location":shelf["code"],
            "loan_history":timeline,"operations_next":expectations}


def fitting_queue(conn,data):
    session=rehearsal_lines.track(conn,code(data,"track"))
    pending=[]
    for row in conn.execute(
        """
        SELECT r.code,t.outcome,t.pair,t.observed FROM rehearsal_requests r
        LEFT JOIN physical_fit_notes t ON t.code=(
            SELECT code FROM physical_fit_notes n WHERE n.request=r.code ORDER BY observed DESC,rowid DESC LIMIT 1
        ) WHERE r.track=? AND r.state='matching' ORDER BY r.opened,r.code
        """,(session["code"],),
    ):
        state="confirmed_fit" if row["outcome"]=="accepted" else "requires_trial"
        pending.append({"request":row["code"],"state":state,"latest_pair":row["pair"],"as_seen":row["observed"]})
    return {"track":session["code"],"fitting_queue":pending}
