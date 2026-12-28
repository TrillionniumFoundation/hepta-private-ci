"""Source-derived renewal consumer view, legal mask and retained first-tie audit.

The view excludes IDs, law labels, true posterior and unread packet contents.
It is a sufficient input-equality key, not a claim that distinct keys imply
distinct hidden vectors. No original policy class is imported or executed.
"""
from pathlib import PurePath
from audit_common import need,integer,boolean,number,word,canonical

PUBLIC_FLOAT_ARRAYS=("duration","reliability","read_price","drive")
PUBLIC_INT_ARRAYS=("read_delay",)
PUBLIC_FLOATS=("latency_price","repair_price","failure_probability","prior_distance")
STATE_KEYS={"tick","budget","pending","broken","last_symbol","last_reliability",
            "history","elapsed","charges","terminal","submitted"}
HISTORY_KEYS={"source_tick","observation_tick","observation","reliability"}

def public_view(p):
    need(type(p) is dict and p.get("schema")=="joint-current-at-due-fixed-deadline-v1",
         "original public schema")
    need(p.get("deadline")==6 and p.get("target_tick")==6
         and p.get("initial_budget")==3,"fixed deadline/budget")
    need(type(p.get("id")) is str and 0<len(p["id"])<=256,"bounded public id")
    for n in (*PUBLIC_FLOAT_ARRAYS,*PUBLIC_INT_ARRAYS,"packets","packet_sha256"):
        need(type(p[n]) is list and len(p[n])==6,"six public entries")
    for x in p["duration"]:need(0<number(x)<=2,"duration")
    for x in p["reliability"]:need(.5<=number(x)<=1,"public reliability")
    for x in p["drive"]:need(number(x) in (-1.,0.,1.),"public drive")
    for x in p["read_delay"]:integer(x,1,2)
    for x in p["read_price"]:need(number(x)>=0,"read price")
    for n in ("latency_price","repair_price"):need(number(p[n])>=0,"public fee")
    need(0<=number(p["failure_probability"])<=1,"failure probability")
    need(number(p["prior_distance"]) in (.125,.375,.75),"fixed prior width")
    for n in p["packets"]:
        need(type(n) is str and PurePath(n).name==n and n not in ("",".",".."),
             "packet name metadata")
    for x in p["packet_sha256"]:
        need(type(x) is str and len(x)==64 and set(x)<=set("0123456789abcdef"),
             "packet hash metadata")
    # Consumers read raw duration/drive in represent and all listed fields in
    # public_features. Exact words retain signed-zero distinctions conservatively.
    return [[n,[word(x).hex() for x in p[n]]] for n in PUBLIC_FLOAT_ARRAYS]+[
           [n,list(p[n])] for n in PUBLIC_INT_ARRAYS]+[
           [n,word(p[n]).hex()] for n in PUBLIC_FLOATS]

def state_view(p,s,pkey):
    need(type(s) is dict and set(s)==STATE_KEYS,"original active-state schema")
    tick=integer(s["tick"],0,6);integer(s["budget"],0,3)
    boolean(s["broken"]);boolean(s["terminal"])
    need(s["terminal"] is False and s["submitted"] is None,"only original active states")
    need(number(s["elapsed"])>=0 and number(s["charges"])>=0,"finite nonnegative state clocks")
    integer(s["last_symbol"],-1,1)
    need(.5<=number(s["last_reliability"])<=1,"last reliability")
    pending=s["pending"]
    if pending is None:
        pending_key=[False,None]
    else:
        need(type(pending) is dict and set(pending)=={"source_tick","due_tick"},
             "pending schema")
        source=integer(pending["source_tick"],0,5)
        due=integer(pending["due_tick"],1,6)
        need(source<tick<due and due==source+p["read_delay"][source],"pending due provenance")
        # source_tick affects how this state was reached, not current consumers.
        pending_key=[True,due]
    hist=s["history"]
    need(type(hist) is list and len(hist)<=3,"bounded completed history")
    rows=[];previous=0
    for item in hist:
        need(type(item) is dict and set(item)==HISTORY_KEYS,"history schema")
        src=integer(item["source_tick"],0,5)
        due=integer(item["observation_tick"],1,tick)
        obs=integer(item["observation"],0,1)
        need(previous<due and due==src+p["read_delay"][src],"ordered current-at-due history")
        need(word(item["reliability"])==word(p["reliability"][due-1]),
             "due-time public reliability identity")
        rows.append([due,obs,word(item["reliability"]).hex()]);previous=due
    if hist:
        need(s["last_symbol"]==2*hist[-1]["observation"]-1
             and word(s["last_reliability"])==word(hist[-1]["reliability"]),
             "last observed fields")
    else:
        need(s["last_symbol"]==0 and word(s["last_reliability"])==word(.5),
             "initial observed fields")
    before=tick<6
    read=bool(before and s["budget"]>0 and not s["broken"]
              and pending is None and tick+p["read_delay"][tick]<=6)
    legal=(True,before,read,bool(before and s["broken"]),True,True)
    skey=[tick,s["budget"],word(s["elapsed"]).hex(),word(s["charges"]).hex(),
          s["broken"],pending_key,s["last_symbol"],word(s["last_reliability"]).hex(),
          s["terminal"]]
    key=canonical(["fit53-renewal-consumed-view-v1",pkey,skey,rows]).encode()
    return key,legal,tick

def initial_state():
    return {"tick":0,"budget":3,"pending":None,"broken":False,"last_symbol":0,
            "last_reliability":.5,"history":[],"elapsed":0.,"charges":0.,
            "terminal":False,"submitted":None}
