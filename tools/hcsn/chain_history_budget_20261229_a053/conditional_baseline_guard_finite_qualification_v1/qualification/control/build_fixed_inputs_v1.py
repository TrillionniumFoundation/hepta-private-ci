"""Author a fixed arithmetic call roster; do not import or call the candidate."""
import copy
import json
from pathlib import Path

ROOT=Path("/tmp/a053-conditional-baseline-guard-finite-v1")
M=1<<30
MAX=(1<<256)-1
def native(x):return {"wire_type":"native","value":x}
def tup(*items):return {"wire_type":"tuple","items":list(items)}
def args(lo=3*M//4,hi=7*M//8,b=0,screen=None,switch=None):
    return {"lower_units":lo,"upper_units":hi,"baseline":b,
      "screen_cost_upper":native(None) if screen is None else tup(*screen),
      "switch_cost_upper":native(None) if switch is None else tup(*switch),
      "history_id":"author-fixed-history-not-real-labels",
      "state_snapshot_id":"author-declared-Q30-interval",
      "calibration_id":"none-author-arithmetic-only",
      "baseline_id":"same-information-assumed-binary",
      "epoch_contract_id":"declared-Markov-contract-not-authenticated"}
cases=[]
def positive(a,purpose):
    cases.append({"id":"P%03d"%(1+sum(x["expect"]["ok"] for x in cases)),
      "arguments":a,"expect":{"ok":True},"purpose":purpose})
intervals=[
 ("point-zero",0,0),("point-one",M,M),("point-half",M//2,M//2),
 ("full-support",0,M),("strict-straddle",M//2-1,M//2+1),
 ("lower-half-including-tie",0,M//2),("upper-half-including-tie",M//2,M),
 ("one-grid-above",M//2+1,M//2+2),("one-grid-below",M//2-2,M//2-1),
 ("wide-positive",3*M//4,M)]
for name,lo,hi in intervals:
    for b in (0,1):
        a=args(lo,hi,b)
        if not cases:a["history_id"]="X"*160
        positive(a,name+"; baseline "+str(b)+"; both costs missing")
costs=[
 ("zero",(0,1),(0,1)),
 ("missing-both",None,None),
 ("missing-screen",None,(1,8)),
 ("missing-switch",(1,8),None),
 ("strict-positive-net",(1,8),(1,8)),
 ("net-equality-positive-screen",(1,4),(1,4)),
 ("net-equality-screen-half",(1,2),(0,1)),
 ("net-equality-switch-half",(0,1),(1,2)),
 ("screen-too-large",(3,4),(0,1)),
 ("switch-too-large",(0,1),(3,4)),
 ("tiny-256bit-denominators",(1,1<<255),(1,1<<255)),
 ("max-256bit-numerator",(MAX,1),(0,1)),
 ("max-both-reducible",(MAX,MAX),(0,1)),
 ("just-below-net-threshold",((1<<254)-1,1<<255),(0,1)),
 ("just-above-net-threshold",((1<<254)+1,1<<255),(0,1)),
 ("noncanonical-reducible-cost",(3,6),(0,1)),
 ("different-denominator-net-equality",(1,3),(1,6)),
 ("different-denominator-positive-net",(1,7),(1,7))]
for name,screen,switch in costs:
    for b in (0,1):
        lo,hi=(3*M//4,7*M//8) if b==0 else (M//8,M//4)
        positive(args(lo,hi,b,screen,switch),name+"; mirrored baseline "+str(b))
for kind in range(6):
    for b in (0,1):
        if kind==0:lo=hi=M//2
        elif kind==1:lo,hi=0,M
        elif kind==2:lo,hi=(0,M//2) if b==0 else (M//2,M)
        elif kind==3:lo,hi=(M//2,3*M//4) if b==0 else (M//4,M//2)
        elif kind==4:lo=hi=0 if b==0 else M
        else:lo,hi=(0,M//4) if b==0 else (3*M//4,M)
        positive(args(lo,hi,b,(1,8),(1,16)),
                 "keep-with-screen-cost kind "+str(kind)+"; baseline "+str(b))
assert len(cases)==68
negative=[]
def reject(field,value,message,purpose):
    a=args(screen=(0,1),switch=(0,1));a[field]=value
    negative.append({"id":"N%03d"%(len(negative)+1),"arguments":a,
      "expect":{"ok":False,"error_type":"ValueError","error_message":message},
      "purpose":purpose})
for field,values in [
 ("lower_units",[True,0.0,"0",None,-1,M+1]),
 ("upper_units",[False,float(M),str(M),None,-1,M+1]),
 ("baseline",[True,-1,2,0.0,"1"])]:
    for v in values:
        reject(field,v,field+": exact integer outside declared domain","exact-type/range "+field)
a=args(M,0,0,(0,1),(0,1))
negative.append({"id":"N%03d"%(len(negative)+1),"arguments":a,
 "expect":{"ok":False,"error_type":"ValueError","error_message":"ordered posterior interval required"},
 "purpose":"reversed endpoints"})
for field,v,format_error in [
 ("history_id","",False),("history_id","x"*161,False),
 ("history_id","contains space",True),("history_id","line\nbreak",True),
 ("history_id","中文",True),("history_id",None,False),("history_id",7,False),
 ("state_snapshot_id","",False),("baseline_id","",False),
 ("calibration_id","",False),("epoch_contract_id","",False)]:
    message=field+(": printable ASCII without spaces required" if format_error
                   else ": bounded identity string required")
    reject(field,v,message,"identity format; no authenticity claim")
cost_bad=[
 (native([0,1]),False),(native("0/1"),False),(native(0),False),
 (tup(),False),(tup(0),False),(tup(0,1,2),False),
 (tup(True,1),True),(tup(0,True),True),(tup(-1,1),True),
 (tup(0.0,1),True),(tup(0,1.0),True),(tup(0,0),True),
 (tup(0,-1),True),(tup(1<<256,1),True),(tup(0,1<<256),True)]
for i,(value,domain) in enumerate(cost_bad):
    field="screen_cost_upper" if i%2==0 else "switch_cost_upper"
    message=field+(": nonnegative bounded exact fraction required" if domain
                  else ": (numerator, denominator) tuple required")
    reject(field,value,message,"cost format or domain; rejected 257-bit cases are not valid costs")
assert len(negative)==44
cases.extend(negative)
assert len(cases)==112 and len({x["id"] for x in cases})==112
doc={"schema":"a053.conditional-guard.fixed-author-inputs.v1",
 "status":"FROZEN_BEFORE_CANDIDATE_IMPORT","case_count":112,
 "positive_cases":68,"negative_cases":44,
 "candidate_public_calls_if_complete":112,"reference_positive_records":68,
 "reference_points_per_positive_including_duplicates":5,
 "reference_probability_points_if_complete":340,
 "reference_actions_per_point":2,"reference_hidden_states_per_action":2,
 "reference_state_loss_terms_if_complete":1360,
 "cost_accounted_positive_records":42,"missing_cost_positive_records":26,
 "new_labels":0,"new_scientific_samples":0,"old_heldout_rows":0,
 "wire":"Only cost fields are tagged; tuple tags become tuples, native tags retain ordinary JSON types.",
 "cases":cases}
path=ROOT/"control/FIXED_INPUTS_V1.json"
with path.open("x",encoding="utf-8") as f:json.dump(doc,f,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n")
roster={"schema":"a053.conditional-guard.exact-call-roster.v1",
 "call_count":112,"order":[{"ordinal":i+1,"id":r["id"],"expect":r["expect"],"purpose":r["purpose"]} for i,r in enumerate(cases)],
 "candidate_initializations":1,"candidate_calls_by_reference":0,
 "same_state_point_positions_may_repeat":True,"scientific_samples":0}
with (ROOT/"control/CALL_ROSTER_V1.json").open("x",encoding="utf-8") as f:json.dump(roster,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps({k:doc[k] for k in ["case_count","positive_cases","negative_cases","reference_probability_points_if_complete","reference_state_loss_terms_if_complete","cost_accounted_positive_records","missing_cost_positive_records"]}))
