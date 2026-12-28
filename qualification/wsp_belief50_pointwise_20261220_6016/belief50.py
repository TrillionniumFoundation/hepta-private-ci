"""Same50 pointwise ideal Belief p in [0,1]; exact saved-word diagnostic only."""
import hashlib,json,math,os,resource,struct,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-belief50-pointwise-20261220-v1"
ROWS=(77,121,154,310,357,420,434,448,493,506,646,761,796,876,879,909,922,963,1003,1014,1033,1138,1141,1190,1192,1240,1262,1384,1401,1560,1637,1652,1747,2067,2080,2103,2117,2131,2138,2189,2191,2192,2197,2203,2219,2222,2246,2263,2275,2277)
ROLES={"Q6","P","HEAD_ROWS","MASK","LABEL","STATE_ROWS","HEAD_RESULT","HEAD_PROTOCOL","ACTOR_SOURCE"}
COUNTS={"states":0,"comparisons":0,"lower_constraints":0,"upper_constraints":0,"independent_comparisons":0,
"new_model_head_H_sigmoid_logit_LP_rank_training_DP_weights":0}
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(x):
 if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,(list,tuple)):return [clean(v) for v in x]
 return x
def save(path,x):
 b=(json.dumps(clean(x),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 need(len(b)<=4194304,"bounded output")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":path.name,"bytes":len(b),"sha256":sha(b)}
def budget():
 need(time.process_time()-CPU0<4 and time.monotonic()-WALL0<12,"finite pointwise budget")
def inputs(p):
 need(set(p["inputs"])==ROLES,"exact nine roles");d={}
 for role,x in p["inputs"].items():
  path=Path(x["path"]);need(path.is_file() and not path.is_symlink(),"regular pinned input")
  need(path.stat().st_size==x["bytes"]<=4194304,"input extent")
  b=path.read_bytes();need(sha(b)==x["sha256"],"input identity "+role);d[role]=b
 need(sum(map(len,d.values()))==283880,"complete nine bytes")
 return d
def limits():
 expected={resource.RLIMIT_CPU:(5,6),resource.RLIMIT_AS:(256<<20,256<<20),resource.RLIMIT_FSIZE:(4<<20,4<<20),
 resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in expected.items()),"actual process limits")
 need(sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)==15,"one CPU nice15")
 return {str(k):list(resource.getrlimit(k)) for k in expected}
def validated(d):
 result=json.loads(d["HEAD_RESULT"]);hp=json.loads(d["HEAD_PROTOCOL"])
 need(result["schema"]=="hepta.current-saved-H-head50-result.v1" and result["exit_code"]==0 and
 result["qualified_only_as_this_finite_saved_H_head_readback"] is True and
 result["inputs_unchanged_after_run"] is True and result["current_head_profile_unchanged"] is True,"original complete head")
 need(result["protocol_sha256"]==sha(d["HEAD_PROTOCOL"]),"head protocol")
 need(tuple(result["completed_state_positions"])==ROWS and tuple(hp["frozen_state_positions"])==ROWS,"all50 order")
 outpins={x["path"]:x for x in result["outputs"]}
 for role,name in (("Q6","ACTUAL_SCORES_Q6.f64le"),("P","ACTUAL_BELIEF_P.f64le"),("HEAD_ROWS","ROW_READBACKS.jsonl")):
  x=outpins[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"original head output "+role)
 inpins={x["name"]:x for x in hp["files"]}
 for role,name in (("MASK","MASKS.uint8"),("LABEL","LABELS.uint8"),("STATE_ROWS","ROW_IDENTITIES.json"),("ACTOR_SOURCE","joint_deploy.py")):
  x=inpins[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"original head input "+role)
 need(len(d["Q6"])==2400 and len(d["P"])==400 and len(d["MASK"])==13728 and len(d["LABEL"])==2288,"full arrays")
 qvalues=struct.unpack("<300d",d["Q6"]);pvalues=struct.unpack("<50d",d["P"])
 need(all(math.isfinite(x) for x in qvalues) and all(math.isfinite(x) and 0<=x<=1 for x in pvalues),"finite saved values")
 masks=d["MASK"];labels=d["LABEL"];need(all(x in (0,1) for x in masks),"Boolean masks")
 ids=json.loads(d["STATE_ROWS"])["rows"];need(len(ids)==2288,"full state identities")
 records=[json.loads(line) for line in d["HEAD_ROWS"].splitlines()];need(len(records)==50,"all saved rows")
 selected=[]
 for k,s in enumerate(ROWS):
  row=records[k];raw=d["Q6"][k*48:(k+1)*48];pr=d["P"][k*8:(k+1)*8]
  legal=[a for a in range(6) if masks[6*s+a]];target=labels[s]
  need(row["state_position"]==s and row["identity"]==ids[s],"state identity")
  need(row["q6_f64le_hex"]==[raw[j:j+8].hex() for j in range(0,48,8)] and row["p_f64le_hex"]==pr.hex(),"original raw words")
  need(row["legal_actions"]==legal and row["existing_requested_label"]==target and target in legal,"original label mask")
  q=tuple(F(x) for x in qvalues[k*6:(k+1)*6])
  need(q[0]==0 and q[4]==-q[5] and -1<=q[5]<=1,"observed baseline terminal structure")
  selected.append((s,ids[s],legal,target,q,F(pvalues[k]),row["observed_lower_index_tie_action"]))
 return selected
def endpoint(items,lower):
 value=(max if lower else min)(x["bound"] for x in items)
 owners=[x for x in items if x["bound"]==value]
 return {"value":value,"open":any(x["strict"] for x in owners),"all_tight_sources":owners}
def inside(lo,hi,x):
 return (x>lo["value"] if lo["open"] else x>=lo["value"]) and (x<hi["value"] if hi["open"] else x<=hi["value"])
def calculate(d):
 reports=[];half=F(1,2)
 for s,identity,legal,w,q,oldp,observed in validated(d):
  budget();intercept=list(q[:4])+[F(1),F(-1)];slope=[0,0,0,0,-2,2]
  lower=[{"kind":"probability_domain","bound":F(0),"strict":False}]
  upper=[{"kind":"probability_domain","bound":F(1),"strict":False}]
  independent=[];comparisons=[]
  for a in legal:
   if a==w:continue
   A=intercept[w]-intercept[a];B=slope[w]-slope[a];strict=a<w
   item={"state_position":s,"winner":w,"competitor":a,"strict":strict,"intercept":A,"p_coefficient":B}
   if B:
    item.update(kind="lower" if B>0 else "upper",bound=-A/B)
    (lower if B>0 else upper).append(item)
    COUNTS["lower_constraints" if B>0 else "upper_constraints"]+=1
   else:
    item.update(kind="independent",passed=A>0 if strict else A>=0)
    independent.append(item);COUNTS["independent_comparisons"]+=1
   comparisons.append(item);COUNTS["comparisons"]+=1
  lo,hi=endpoint(lower,True),endpoint(upper,False)
  failures=[x for x in independent if not x["passed"]]
  ordered=lo["value"]<hi["value"] or (lo["value"]==hi["value"] and not(lo["open"] or hi["open"]))
  possible=ordered and not failures
  signs=[]
  if possible:
   if lo["value"]<half:signs.append(-1)
   if inside(lo,hi,half):signs.append(0)
   if hi["value"]>half:signs.append(1)
  oldsign=int(q[5]>0)-int(q[5]<0)
  reports.append({"state_position":s,"identity":identity,"target":w,"legal_actions":legal,
  "fixed_actual_q0_to_q3":q[:4],"saved_actual_p":oldp,"saved_actual_terminal5":q[5],
  "existing_observed_action":observed,"all_comparisons":comparisons,
  "p_interval":{"lower":lo,"upper":hi,"bounds_nonempty":ordered,"independent_failures":failures,"nonempty":possible},
  "ideal_terminal_t_interval":{"lower":2*lo["value"]-1,"upper":2*hi["value"]-1,
  "lower_open":lo["open"],"upper_open":hi["open"],"nonempty":possible,"definition":"t=q5=-q4=2p-1"},
  "allowed_ideal_terminal_signs":signs,"saved_actual_terminal_sign":oldsign,
  "must_change_saved_terminal_sign_in_reference":possible and oldsign not in signs,
  "saved_actual_p_inside_ideal_interval":possible and inside(lo,hi,oldp)})
  COUNTS["states"]+=1
 need(COUNTS["states"]==50 and COUNTS["comparisons"]<=250 and COUNTS["comparisons"]==
 sum(COUNTS[k] for k in ("lower_constraints","upper_constraints","independent_comparisons")),"complete comparison accounting")
 empty=[x["state_position"] for x in reports if not x["p_interval"]["nonempty"]]
 return {"schema":"hepta.belief50-pointwise-result.v1","scientific_key":KEY,"diagnostic_completed":True,
 "counts":dict(COUNTS),"frozen_state_positions":list(ROWS),"all50_rows":reports,
 "pointwise_ideal_p_outer_infeasible_positions":empty,"all50_pointwise_ideal_p_outer_feasible":not empty,
 "fixed_nonterminal_independent_failure_positions":[x["state_position"] for x in reports if x["p_interval"]["independent_failures"]],
 "must_change_saved_terminal_sign_positions":[x["state_position"] for x in reports if x["must_change_saved_terminal_sign_in_reference"]],
 "shared_B49_feasibility_verified":False,"actual_FP_Belief_domain_exclusion_admitted":False,
 "original196_parameter_candidate_created":False,"full2288_or_NDU_verified":False,"OOS_evaluation":False,
 "exp_logit_inverse_or_shared_solver_evaluations":0,"automatic_retry":False,
 "scope":"Same exposed50 actual Q0..3 and original masks/labels. Ideal q4=1-2p,q5=2p-1 with independent real p in [0,1]; pointwise necessary relaxation only. No actual-FP/shared-B49/OOS admission."}
def main():
 need(len(sys.argv)==3,"protocol path SHA")
 raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],"protocol identity")
 p=json.loads(raw);need(p["schema"]=="hepta.belief50-pointwise-protocol.v1" and p["scientific_key"]==KEY,"scope")
 need(Path(__file__).resolve()==Path(p["worker"]["path"]) and sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"worker identity")
 need(p["frozen_state_positions"]==list(ROWS),"all50 order")
 out=Path.cwd().resolve();need(out==Path(p["execution_root"])/"scientific" and not any(out.iterdir()),"fresh output")
 save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"maximum_diagnostics":1,"automatic_retry":False})
 result={"diagnostic_completed":False,"scientific_key":KEY};code=2
 try:
  observed=limits();d=inputs(p);result.update(calculate(d));inputs(p)
  need(Path(sys.argv[1]).read_bytes()==raw,"unchanged protocol")
  result.update(input_pins_unchanged=True,observed_limits=observed);code=0
 except BaseException as e:
  result.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc(),counts=dict(COUNTS))
 result.update(exit_code=code,CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,
 maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 identity=save(out/"RESULT.json",result);print(json.dumps({"diagnostic_completed":result["diagnostic_completed"],"exit_code":code,"result":identity},sort_keys=True),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
