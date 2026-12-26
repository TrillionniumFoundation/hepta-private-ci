"""Frozen50 common terminal-score offset: exact interval diagnosis, no model."""
import hashlib,json,math,os,resource,struct,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-currentq-commonc50-20261220-v2"
ROWS=(77,121,154,310,357,420,434,448,493,506,646,761,796,876,879,909,922,963,1003,1014,1033,1138,1141,1190,1192,1240,1262,1384,1401,1560,1637,1652,1747,2067,2080,2103,2117,2131,2138,2189,2191,2192,2197,2203,2219,2222,2246,2263,2275,2277)
ROLES={"Q6","HEAD_ROWS","MASK","LABEL","STATE_ROWS","HEAD_RESULT","HEAD_PROTOCOL"}
COUNTS={"states":0,"comparisons":0,"lower_constraints":0,"upper_constraints":0,"independent_comparisons":0,
"new_model_H_head_sigmoid_DP_rank_LP_weights_labels":0,"HIA_common_reference_invocations":0}
def need(x,m):
 if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(x):
 if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,(list,tuple)):return [clean(v) for v in x]
 return x
def save(path,v):
 b=(json.dumps(clean(v),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 need(len(b)<=4194304,"bounded output")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":path.name,"bytes":len(b),"sha256":sha(b)}
def budget():
 need(time.process_time()-CPU0<4 and time.monotonic()-WALL0<12,"internal common-c budget")
def read_inputs(p):
 need(set(p["inputs"])==ROLES,"exact seven input roles");data={}
 for role,x in p["inputs"].items():
  path=Path(x["path"]);need(path.is_file() and not path.is_symlink(),"regular source "+role)
  need(path.stat().st_size==x["bytes"]<=4194304,"input extent")
  b=path.read_bytes();need(sha(b)==x["sha256"],"input pin "+role);data[role]=b
 need(sum(map(len,data.values()))==279035,"full seven input bytes")
 return data
def limits():
 expected={resource.RLIMIT_CPU:(5,6),resource.RLIMIT_AS:(256<<20,256<<20),
 resource.RLIMIT_FSIZE:(4<<20,4<<20),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in expected.items()),"actual process limits")
 need(sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)==15,"affinity nice")
 return {str(k):list(resource.getrlimit(k)) for k in expected}
def validated_rows(d):
 head=json.loads(d["HEAD_RESULT"]);hp=json.loads(d["HEAD_PROTOCOL"])
 need(head["schema"]=="hepta.current-saved-H-head50-result.v1" and head["exit_code"]==0 and
 head["qualified_only_as_this_finite_saved_H_head_readback"] is True and
 head["inputs_unchanged_after_run"] is True and head["current_head_profile_unchanged"] is True,"frozen successful head readback")
 need(head["protocol_sha256"]==sha(d["HEAD_PROTOCOL"]),"head protocol identity")
 need(tuple(head["completed_state_positions"])==ROWS and tuple(hp["frozen_state_positions"])==ROWS,"fixed all50 order")
 for field,n in (("row_heads_completed",50),("sigmoid_completed",50),("terminal_expressions_completed",100),("row_records_completed",50)):
  need(head["counts"][field]==n,"complete head provenance counts")
 outputpins={x["path"]:x for x in head["outputs"]}
 for role,name in (("Q6","ACTUAL_SCORES_Q6.f64le"),("HEAD_ROWS","ROW_READBACKS.jsonl")):
  x=outputpins[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"head raw output identity")
 inputpins={x["name"]:x for x in hp["files"]}
 for role,name in (("MASK","MASKS.uint8"),("LABEL","LABELS.uint8"),("STATE_ROWS","ROW_IDENTITIES.json")):
  x=inputpins[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"original head input identity")
 need(len(d["Q6"])==2400 and len(d["MASK"])==2288*6 and len(d["LABEL"])==2288,"complete arrays")
 masks=d["MASK"];labels=d["LABEL"];need(all(x in (0,1) for x in masks),"canonical legal mask")
 identities=json.loads(d["STATE_ROWS"])["rows"];need(len(identities)==2288,"full identities")
 records=[json.loads(line) for line in d["HEAD_ROWS"].splitlines()];need(len(records)==50,"complete row records")
 values=struct.unpack("<300d",d["Q6"]);need(all(math.isfinite(x) for x in values),"finite actual saved scores")
 selected=[]
 for k,s in enumerate(ROWS):
  budget();row=records[k];raw=d["Q6"][k*48:(k+1)*48]
  need(row["state_position"]==s and row["identity"]==identities[s],"fixed state identity")
  need(row["q6_f64le_hex"]==[raw[i:i+8].hex() for i in range(0,48,8)],"complete saved score words")
  legal=[a for a in range(6) if masks[6*s+a]];target=labels[s]
  need(legal==row["legal_actions"] and target==row["existing_requested_label"] and target in legal,"fixed labels and legal actions")
  q=tuple(F(x) for x in values[k*6:(k+1)*6]);need(q[0]==0,"STOP fixed zero")
  observed=legal[0]
  for a in legal[1:]:
   if q[a]>q[observed]:observed=a
  need(observed==row["observed_lower_index_tie_action"],"stored actual action")
  selected.append((s,identities[s],legal,target,q,observed,row["q6_f64le_hex"]))
 return selected
def endpoint(constraints,lower):
 if not constraints:return {"value":None,"unbounded":"negative_infinity" if lower else "positive_infinity","open":False,"owners":[]}
 value=(max if lower else min)(x["bound"] for x in constraints)
 owners=[x for x in constraints if x["bound"]==value]
 return {"value":value,"unbounded":None,"open":any(x["strict"] for x in owners),"owners":owners}
def interval(lower,upper,independent):
 lo,hi=endpoint(lower,True),endpoint(upper,False)
 if lo["value"] is None or hi["value"] is None:bounds_consistent=True
 elif lo["value"]<hi["value"]:bounds_consistent=True
 elif lo["value"]>hi["value"]:bounds_consistent=False
 else:bounds_consistent=not(lo["open"] or hi["open"])
 failures=[x for x in independent if not x["passed"]]
 return {"lower":lo,"upper":hi,"bound_interval_nonempty":bounds_consistent,
 "independent_comparisons_pass":not failures,"independent_failures":failures,
 "reference_real_offset_set_nonempty":bounds_consistent and not failures}
def calculate(d):
 rows=validated_rows(d);lower=[];upper=[];independent=[];out=[]
 for s,identity,legal,w,q,observed,hexwords in rows:
  budget();ls=[];us=[];ins=[];comparisons=[]
  for a in legal:
   if a==w:continue
   strict=a<w;coefficient=int(a>=4)-int(w>=4)
   gap=q[w]-q[a]
   item={"state_position":s,"winner":w,"competitor":a,"strict":strict,
   "constant_gap":gap,"common_c_coefficient":coefficient}
   if coefficient==1:
    item.update(kind="lower",bound=-gap);ls.append(item);lower.append(item);COUNTS["lower_constraints"]+=1
   elif coefficient==-1:
    item.update(kind="upper",bound=gap);us.append(item);upper.append(item);COUNTS["upper_constraints"]+=1
   else:
    need(coefficient==0,"common-c coefficient")
    item.update(kind="independent",passed=gap>0 if strict else gap>=0);ins.append(item);independent.append(item)
    COUNTS["independent_comparisons"]+=1
   comparisons.append(item);COUNTS["comparisons"]+=1
  out.append({"state_position":s,"identity":identity,"target":w,"legal_actions":legal,
   "existing_observed_action":observed,"actual_saved_q6_f64le_hex":hexwords,
   "all_legal_target_comparisons":comparisons,"interval":interval(ls,us,ins)})
  COUNTS["states"]+=1
 need(COUNTS["states"]==50 and COUNTS["comparisons"]<=250 and
 COUNTS["comparisons"]==sum(COUNTS[k] for k in ("lower_constraints","upper_constraints","independent_comparisons")),"complete comparison accounting")
 glob=interval(lower,upper,independent)
 return {"schema":"hepta.frozen50-terminal-commonc-exact-interval-result.v2","diagnostic_completed":True,
 "scientific_key":KEY,"frozen_state_positions":list(ROWS),"counts":dict(COUNTS),"global_interval":glob,
 "all50_rows":out,"reference_score_family":"Q'_a = saved_Q_a - c for a in {4,5}; Q'_a = saved_Q_a for a in {0,1,2,3}",
 "real_score_offset_infeasible":not glob["reference_real_offset_set_nonempty"],
 "actual_parameter_edit_or_FP_infeasibility_admitted":False,"new_checkpoint_or_quality_claimed":False,
 "OOS_evaluation":False,"candidate_c_selected":False,"automatic_retry":False,
 "scope":"All frozen50 exposed score rows only. Exact rational reference score shift with lower-index ties; no model forward, weight candidate, NDU, actual FP deployment, or OOS claim."}
def main():
 need(len(sys.argv)==3,"protocol path and SHA")
 raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],"protocol SHA")
 p=json.loads(raw);need(p["schema"]=="hepta.frozen50-terminal-commonc-exact-interval-protocol.v2" and p["scientific_key"]==KEY,"protocol scope")
 need(Path(__file__).resolve()==Path(p["worker"]["path"]) and sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"frozen worker")
 need(p["frozen_state_positions"]==list(ROWS),"exact50 protocol")
 out=Path.cwd().resolve();need(out==Path(p["execution_root"])/"scientific" and not any(out.iterdir()),"fresh science output")
 result={"diagnostic_completed":False,"scientific_key":KEY};exit_code=2
 save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"maximum_replays":1,"automatic_retry":False})
 try:
  observed=limits();data=read_inputs(p);result.update(calculate(data))
  read_inputs(p);need(sha(Path(sys.argv[1]).read_bytes())==sha(raw),"unchanged protocol")
  result["input_pins_unchanged"]=True;result["observed_limits"]=observed;exit_code=0
 except BaseException as e:
  result.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc(),counts=dict(COUNTS))
 result.update(exit_code=exit_code,CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,
 maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 identity=save(out/"RESULT.json",result)
 print(json.dumps({"exit_code":exit_code,"diagnostic_completed":result["diagnostic_completed"],"result":identity},sort_keys=True),flush=True)
 return exit_code
if __name__=="__main__":sys.exit(main())
