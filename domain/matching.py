"""Learn recency-weighted flex preference behind strict physical fit eligibility."""
from hashlib import sha256
import json
from math import exp

from runtime.dispatch import canonical
from runtime.errors import BusinessError

from domain import dancer_fit, rehearsal_lines, shoe_store
from domain.input import code, integer, require_row

HALF_LIFE=12000


def learn(recent,flex,time):
    useful=0.0
    chosen=0.0
    for row in recent:
        if row["flex"]!=flex or row["observed"]>=time:
            continue
        age=time-row["observed"]
        relevance=exp(-.69314718056*age/HALF_LIFE)
        useful+=relevance
        chosen+=relevance*row["chosen"]
    posterior=(1.0+chosen)/(2.0+useful)
    return posterior,useful


def assess(conn,current,profile,track,as_of):
    available=[]
    ignored={}
    raw=[]
    memory=dancer_fit.choices(conn,profile,as_of)
    supplies=conn.execute(
        """
        SELECT s.*,r.revision AS rack_revision FROM rehearsal_shoes s
        JOIN rehearsal_racks r ON r.code=s.rack
        WHERE r.troupe=? ORDER BY s.pair LIMIT 100
        """,(track["troupe"],),
    )
    for row in supplies:
        stamp,failure=shoe_store.readiness(conn,row,as_of)
        station=rehearsal_lines.rack(conn,row["rack"])
        if not rehearsal_lines.desk_access(track,station):
            failure="unreachable_or_wrong_rehearsal_room"
        elif row["sole"]!=rehearsal_lines.SOLE_FOR[track["surface"]]:
            failure="wrong_rehearsal_surface"
        if failure is None:
            failure=dancer_fit.fit_reason(profile,row,stamp)
        hard=(row["pair"],row["revision"],station["revision"],stamp["code"] if stamp else None,failure)
        raw.append(hard)
        if failure:
            ignored[row["pair"]]=failure
            continue
        posterior,evidence=learn(memory,row["flex"],as_of)
        fit=dancer_fit.fit_distance(profile,stamp)
        preference=.10 if profile["default_flex"]==row["flex"] else 0
        score=.65*(1-fit/14)+.25*posterior+preference
        available.append({
            "pair":row["pair"],"rack":row["rack"],"revision":row["revision"],"measurement":stamp["code"],
            "score":round(score,6),"flex":row["flex"],"fit_distance_mm":fit,
            "posterior":round(posterior,6),"effective_feedback":round(evidence,5),
        })
    digest=sha256(canonical({
        "profile_version":profile["revision"],"track_version":track["revision"],"request":current["code"],"inputs":raw,
    }).encode()).hexdigest()
    return available,ignored,digest


def sort_options(entries,limit):
    return sorted(entries,key=lambda item:(-item["score"],item["fit_distance_mm"],item["pair"]))[:limit]


def create(conn,data):
    current,profile,track=dancer_fit.require_open(conn,code(data,"request"))
    now=integer(data,"as_of")
    if not current["opened"]<=now<track["ends"]:
        raise BusinessError("Build a fit list during an open rehearsal request")
    limit=integer(data,"limit",minimum=1,maximum=15)
    candidates,blocked,identity=assess(conn,current,profile,track,now)
    key=code(data,"offer")
    selected=sort_options(candidates,limit)
    report={"offer":key,"request":current["code"],"track":track["code"],"snapshot":identity,
            "options":selected,"blocked":blocked,"as_of":now}
    conn.execute("INSERT INTO fitting_options VALUES(?,?,?,?,?)",
                 (key,current["code"],now,identity,canonical(report)))
    return report


def offer(conn,key):
    item=require_row(conn.execute("SELECT ranked FROM fitting_options WHERE code=?",(key,)).fetchone(),
                     "Physical shoe matching offer not found")
    return json.loads(item["ranked"])


def explain(conn,data):
    old=offer(conn,code(data,"offer"))
    now=integer(data,"as_of")
    if now<old["as_of"]:
        raise BusinessError("Compare shoe availability after the original offer")
    current,profile,track=dancer_fit.require_open(conn,old["request"])
    candidates,blocked,identity=assess(conn,current,profile,track,now)
    previous={row["pair"] for row in old["options"]}
    available={row["pair"] for row in candidates}
    return {"offer":old["offer"],"fresh":identity==old["snapshot"],
            "removed":[{"pair":key,"reason":blocked[key]} for key in sorted(previous-available)],
            "new":sorted(available-previous)}


def preference_card(conn,data):
    person=dancer_fit.dancer(conn,code(data,"dancer"))
    stamp=integer(data,"as_of")
    samples=dancer_fit.choices(conn,person,stamp)
    clues=[]
    for kind in sorted(shoe_store.FLEX):
        probability,weighted=learn(samples,kind,stamp)
        clues.append({"flex":kind,"fit_posterior":round(probability,6),"effective_feedback":round(weighted,5)})
    return {"profile":person["code"],"consent":bool(person["preferences_ok"]),"as_of":stamp,"flex":clues}


def simulate_fit(conn,data):
    key=code(data,"request")
    current,profile,track=dancer_fit.require_open(conn,key)
    now=integer(data,"as_of")
    chosen=code(data,"pair")
    compatible,excluded,_=assess(conn,current,profile,track,now)
    entry=next((row for row in compatible if row["pair"]==chosen),None)
    if entry is None:
        return {"pair":chosen,"eligible":False,"reason":excluded.get(chosen,"different_troupe")}
    return {"pair":chosen,"eligible":True,"measured_fit":entry["fit_distance_mm"],"rank_evidence":entry}


def station_coverage(conn,data):
    current,profile,track=dancer_fit.require_open(conn,code(data,"request"))
    now=integer(data,"as_of")
    options,holds,_=assess(conn,current,profile,track,now)
    groups={}
    for entry in options:
        rack=entry["rack"]
        prev=groups.setdefault(rack,{"eligible":0,"best_score":0})
        prev["eligible"]+=1
        prev["best_score"]=max(prev["best_score"],entry["score"])
    counts={label:list(holds.values()).count(label) for label in sorted(set(holds.values()))}
    return {"track":track["code"],"by_rack":groups,"holds_by_reason":counts}
