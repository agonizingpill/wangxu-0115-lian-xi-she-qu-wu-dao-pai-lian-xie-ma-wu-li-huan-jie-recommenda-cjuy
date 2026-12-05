"""Seed Willow River dancing troupe, physical shelves, and original sample fits."""
from runtime.errors import BusinessError

from domain import dancer_fit, loan_registry, matching, shoe_store

TEAM="TEAM-WAVE"
TRACK="MARLEY-EVE"
RACK="RACK-MAIN"
SIDE="RACK-ALCOVE"
TIME=29600
PROFILE="DANCER-A"

WORN=(
    ("PAIR-RIVER","REED-FLEX","split","soft","standard",245,246),
    ("PAIR-BANK","BANK-FIRM","split","firm","standard",246,246),
    ("PAIR-TIDE","REED-FLEX","split","soft","standard",254,255),
    ("PAIR-SAND","BROAD-FLEX","split","soft","wide",245,246),
    ("PAIR-WOOD","SUEDE-LOW","suede","firm","standard",245,246),
)


def seed(conn):
    conn.execute("INSERT OR IGNORE INTO dance_troupes VALUES(?,?)",(TEAM,"河湾社区舞团"))
    conn.execute("INSERT OR IGNORE INTO dance_troupes VALUES('TEAM-RIDGE','坡顶社区舞团')")
    conn.executemany("INSERT OR IGNORE INTO rehearsal_racks(code,troupe,room,reachable) VALUES(?,?,?,1)",
                     [(RACK,TEAM,"STUDIO-RED"),(SIDE,TEAM,"STUDIO-ALCOVE"),("RACK-GUEST","TEAM-RIDGE","STUDIO-RED")])
    conn.executemany(
        "INSERT OR IGNORE INTO rehearsal_tracks(code,troupe,room,surface,starts,ends,state) VALUES(?,?,?,?,?,?,'active')",
        [(TRACK,TEAM,"STUDIO-RED","marley",30000,33000),("WOOD-NEXT",TEAM,"STUDIO-ALCOVE","wood",35000,38000),
         ("GUEST-NEXT","TEAM-RIDGE","STUDIO-RED","marley",35000,38000)],
    )
    for key,model,sole,flex,width,left,right in WORN:
        conn.execute(
            """
            INSERT OR IGNORE INTO rehearsal_shoes(pair,rack,model,sole,flex,width,left_tag,right_tag,state)
            VALUES(?,?,?,?,?,?,?,?,'ready')
            """,(key,RACK,model,sole,flex,width,f"L-{key}",f"R-{key}"),
        )
        conn.execute("INSERT OR IGNORE INTO shoe_checks VALUES(?,?,28000,?,?,1,?,?)",
                     (f"BASE-{key}",key,left,right,f"L-{key}",f"R-{key}"))
    conn.executemany("INSERT OR IGNORE INTO dancer_measurements VALUES(?,?,?,241,242,'standard','soft',1,1)",
                     [(PROFILE,TEAM,"柳湾"),("DANCER-B",TEAM,"归帆"),("DANCER-C","TEAM-RIDGE","薄苇")])
    conn.executemany("INSERT OR IGNORE INTO fit_feedback(code,dancer,flex,observed,chosen) VALUES(?,?,?,?,?)",
                     [(f"HISTORY-F{i}",PROFILE,"soft" if i%2==0 else "firm",18000+i*720,int(i%2==0 or i==1))
                      for i in range(12)])
    return {"rehearsal_tracks":3,"shoe_pairs":len(WORN),"earlier_confirmed_fit_choices":12}


def request_form(key="REQ-ONE",dancer=PROFILE):
    return {"request":key,"dancer":dancer,"track":TRACK,"opened":29000}


def fit_form(pair="PAIR-BANK",offer="BOOK-FIT",request="REQ-ONE",note="ACTUAL-FIT"):
    return {"request":request,"offer":offer,"pair":pair,"rack":RACK,"note":note,"outcome":"accepted",
            "observed":29800,"left_tag":f"L-{pair}","right_tag":f"R-{pair}"}


def demo(conn):
    current=dancer_fit.begin(conn,request_form())
    offer=matching.create(conn,{"offer":"BEFORE-MOVE","request":current["code"],"as_of":TIME,"limit":4})
    shoe_store.move(conn,{"pair":"PAIR-RIVER","rack":SIDE,"revision":1})
    blocked=""
    try:
        loan_registry.fit_pick(conn,fit_form("PAIR-RIVER","BEFORE-MOVE"))
    except BusinessError as error:
        blocked=str(error)
    fresh=matching.create(conn,{"offer":"BOOK-FIT","request":current["code"],"as_of":TIME,"limit":4})
    physical=loan_registry.fit_pick(conn,fit_form())
    dancer_fit.feedback(conn,{"trial":physical["code"],"feedback":"COMMENT-1","chosen":True,"observed":29810})
    receipt={"loan":"SIGNED-ONE","note":physical["code"],"at":29900,"left_tag":"L-PAIR-BANK","right_tag":"R-PAIR-BANK"}
    acquired=loan_registry.collect(conn,receipt)
    visit=loan_registry.return_pair(conn,{**receipt,"receipt":"SHELF-RETURN","at":32990,"clean":True})
    return {"earlier_rank":offer["options"],"fresh_rank":fresh["options"],"stale_error":blocked,
            "physical_loan":acquired,"return":visit,"updated_preference":matching.preference_card(conn,{"dancer":PROFILE,"as_of":32000})}
