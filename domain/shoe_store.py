"""Maintain each left-right physical pair and latest observed fit measurements."""
from runtime.errors import BusinessError

from domain.input import boolean, choice, code, integer, require_row, transition
from domain.rehearsal_lines import rack

WIDTHS={"narrow","standard","wide"}
FLEX={"soft","firm"}
SOLES={"split","suede"}


def pair(conn,key):
    return require_row(conn.execute("SELECT * FROM rehearsal_shoes WHERE pair=?",(key,)).fetchone(),
                       "Serialized rehearsal shoes not found")


def identify(current,data):
    if (code(data,"left_tag"),code(data,"right_tag"))!=(current["left_tag"],current["right_tag"]):
        raise BusinessError("Matched left and right shoe tags must both agree")


def add(conn,data):
    serial=code(data,"pair")
    station=rack(conn,code(data,"rack"))
    left,right=code(data,"left_tag"),code(data,"right_tag")
    if left==right or conn.execute(
        "SELECT 1 FROM rehearsal_shoes WHERE left_tag IN (?,?) OR right_tag IN (?,?)",
        (left,right,left,right),
    ).fetchone():
        raise BusinessError("A physical shoe tag cannot belong to another pair")
    fields=(code(data,"model"),choice(data,"sole",SOLES),choice(data,"flex",FLEX),choice(data,"width",WIDTHS))
    conn.execute(
        """
        INSERT INTO rehearsal_shoes(pair,rack,model,sole,flex,width,left_tag,right_tag,state)
        VALUES(?,?,?,?,?,?,?,?,'held')
        """,(serial,station["code"],*fields,left,right),
    )
    transition(conn,serial,"pair-registered",station["code"])
    return pair(conn,serial)


def latest(conn,key):
    row=conn.execute(
        "SELECT * FROM shoe_checks WHERE pair=? ORDER BY observed DESC,code LIMIT 1",(key,),
    ).fetchone()
    return dict(row) if row else None


def check(conn,data):
    current=pair(conn,code(data,"pair"))
    identify(current,data)
    if current["state"]=="borrowed":
        raise BusinessError("A borrowed pair cannot pass an in-stock fit measurement")
    expected=integer(data,"revision",minimum=1)
    if current["revision"]!=expected:
        raise BusinessError("Physical fit evidence version changed")
    stamp=integer(data,"observed")
    previous=latest(conn,current["pair"])
    if previous is not None and stamp<=previous["observed"]:
        raise BusinessError("New fit note must follow the prior measurement")
    returned=conn.execute(
        """
        SELECT MAX(r.observed) AS last_return FROM shoe_returns r JOIN shoe_loans l ON l.code=r.loan
        WHERE l.pair=?
        """,(current["pair"],),
    ).fetchone()["last_return"]
    if returned is not None and stamp<=returned:
        raise BusinessError("New stock check must follow the latest physical return")
    lengths=(integer(data,"left_mm",minimum=120,maximum=340),integer(data,"right_mm",minimum=120,maximum=340))
    if abs(lengths[0]-lengths[1])>10:
        raise BusinessError("Mismatched left and right size marks require a manual custody check")
    cleanliness=boolean(data,"clean")
    ref=code(data,"check")
    conn.execute("INSERT INTO shoe_checks VALUES(?,?,?,?,?,?,?,?)",
                 (ref,current["pair"],stamp,*lengths,cleanliness,current["left_tag"],current["right_tag"]))
    condition="ready" if cleanliness else "held"
    conn.execute("UPDATE rehearsal_shoes SET state=?,revision=revision+1 WHERE pair=?",(condition,current["pair"]))
    transition(conn,current["pair"],"pair-measured",ref)
    return {"pair":pair(conn,current["pair"]),"check":latest(conn,current["pair"])}


def move(conn,data):
    unit=pair(conn,code(data,"pair"))
    target=rack(conn,code(data,"rack"))
    previous=rack(conn,unit["rack"])
    if unit["state"]=="borrowed" or not target["reachable"]:
        raise BusinessError("Borrowed pair or inaccessible shelf cannot be relocated here")
    if target["troupe"]!=previous["troupe"]:
        raise BusinessError("Physical relocation must remain within the same registered troupe")
    if integer(data,"revision",minimum=1)!=unit["revision"]:
        raise BusinessError("Shoe pair location changed before relocation")
    conn.execute("UPDATE rehearsal_shoes SET rack=?,revision=revision+1 WHERE pair=?",(target["code"],unit["pair"]))
    transition(conn,unit["pair"],"pair-relocated",target["code"])
    return pair(conn,unit["pair"])


def readiness(conn,current,as_of):
    paper=latest(conn,current["pair"])
    if current["state"]!="ready":
        return None,"pair_"+current["state"]
    if not paper or not paper["clean"]:
        return None,"no_current_hygiene_witness"
    if not 0<=as_of-paper["observed"]<=14400:
        return None,"shoe_size_witness_stale"
    return paper,None


def inventory(conn,data):
    station=rack(conn,code(data,"rack"))
    units=[]
    for row in conn.execute("SELECT * FROM rehearsal_shoes WHERE rack=? ORDER BY pair",(station["code"],)):
        units.append({**dict(row),"last_measurement":latest(conn,row["pair"])})
    return {"rack":station,"pairs":units}


def risk_review(conn,data):
    point=rack(conn,code(data,"rack"))
    as_of=integer(data,"as_of")
    results=[]
    for current in inventory(conn,{"rack":point["code"]})["pairs"]:
        paper,failure=readiness(conn,current,as_of)
        if failure:
            results.append({"pair":current["pair"],"state":current["state"],"blocker":failure})
        else:
            results.append({"pair":current["pair"],"state":"ready","check":paper["code"]})
    return {"rack":point["code"],"stations_open":bool(point["reachable"]),"condition_table":results}


def witness_comparison(conn,data):
    unit=pair(conn,code(data,"pair"))
    observed=integer(data,"as_of")
    current,reason=readiness(conn,unit,observed)
    checks=[dict(row) for row in conn.execute(
        """
        SELECT code,left_mm,right_mm,observed,clean FROM shoe_checks
        WHERE pair=? AND observed<=? ORDER BY observed DESC LIMIT 6
        """,(unit["pair"],observed),
    )]
    change=None
    if len(checks)>=2:
        first,prior=checks[:2]
        change={side:first[side]-prior[side] for side in ("left_mm","right_mm")}
    return {"pair":unit["pair"],"current_measurement":current["code"] if current else None,
            "hold":reason,"last_witnesses":checks,"latest_change_mm":change}
