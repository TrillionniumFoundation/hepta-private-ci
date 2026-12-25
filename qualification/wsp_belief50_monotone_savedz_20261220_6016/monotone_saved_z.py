"""Same50 exact feasibility for nondecreasing real p=f(saved binary64 z); no model."""
import hashlib,json,math,os,resource,struct,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-belief50-monotonez-20261220-v1"
OLD_KEY="wsp601614-belief50-pointwise-20261220-v1"
ROWS=(77,121,154,310,357,420,434,448,493,506,646,761,796,876,879,909,922,963,1003,1014,1033,1138,1141,1190,1192,1240,1262,1384,1401,1560,1637,1652,1747,2067,2080,2103,2117,2131,2138,2189,2191,2192,2197,2203,2219,2222,2246,2263,2275,2277)
ROLES={"BELIEF_RESULT","BELIEF_PROTOCOL","BELIEF_INTENT","HEAD_OUT4","HEAD_RESULT","HEAD_ROWS","HEAD_PROTOCOL","Q6","P"}
PAIR={"lower_state_position":2277,"upper_state_position":2117,
"lower":{"numerator":"10079965461623701","denominator":"18014398509481984","open":True},
"upper":{"numerator":"79476484504182513","denominator":"144115188075855872","open":False}}
COUNTS={"states":0,"saved_logit_words":0,"exact_sorts":0,"equal_z_groups":0,
"prefix_interval_checks":0,"preregistered_pair_checks":0,
"original190_comparisons_recomputed":0,"model_H_head_sigmoid_log_inverse_LP_training_DP_weights":0,
"candidate_probabilities_or_calibration_functions_constructed":0}
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(x):
 if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,(list,tuple)):return [clean(v) for v in x]
 return x
def fraction(x):
 need(isinstance(x,dict) and isinstance(x.get("numerator"),str) and isinstance(x.get("denominator"),str),"rational schema")
 n,d=x["numerator"],x["denominator"];need(len(n)<=400 and len(d)<=400,"bounded rational words")
 v=F(int(n),int(d));need(str(v.numerator)==n and str(v.denominator)==d,"canonical rational")
 return v
def save(path,x):
 b=(json.dumps(clean(x),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 need(len(b)<=4194304,"bounded output")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":path.name,"bytes":len(b),"sha256":sha(b)}
def budget():
 need(time.process_time()-CPU0<4 and time.monotonic()-WALL0<12,"finite monotone diagnostic budget")
def inputs(p):
 need(set(p["inputs"])==ROLES,"exact nine input roles");d={}
 for role,x in p["inputs"].items():
  budget();path=Path(x["path"]);need(path.is_file() and not path.is_symlink(),"regular pinned input")
  need(path.stat().st_size==x["bytes"]<=4194304,"input extent")
  b=path.read_bytes();need(sha(b)==x["sha256"],"input identity "+role);d[role]=b
 need(sum(map(len,d.values()))==305414,"complete nine bytes")
 return d
def limits():
 expected={resource.RLIMIT_CPU:(5,6),resource.RLIMIT_AS:(256<<20,256<<20),resource.RLIMIT_FSIZE:(4<<20,4<<20),
 resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in expected.items()),"actual process limits")
 need(sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)==15,"one CPU nice15")
 return {str(k):list(resource.getrlimit(k)) for k in expected}
def nonempty(lo,hi):
 return lo["value"]<hi["value"] or (lo["value"]==hi["value"] and not (lo["open"] or hi["open"]))
def read_endpoint(x):
 need(isinstance(x,dict) and type(x.get("open")) is bool and isinstance(x.get("all_tight_sources"),list),"endpoint schema")
 v=fraction(x["value"]);need(0<=v<=1,"outer probability domain")
 need(len(x["all_tight_sources"])>=1,"retained endpoint provenance")
 return {"value":v,"open":x["open"],"all_tight_sources":x["all_tight_sources"]}
def validate(d):
 b=json.loads(d["BELIEF_RESULT"]);bp=json.loads(d["BELIEF_PROTOCOL"]);bi=json.loads(d["BELIEF_INTENT"])
 hr=json.loads(d["HEAD_RESULT"]);hp=json.loads(d["HEAD_PROTOCOL"])
 need(b["schema"]=="hepta.belief50-pointwise-result.v1" and b["scientific_key"]==OLD_KEY
 and b["diagnostic_completed"] is True and b["exit_code"]==0 and b["input_pins_unchanged"] is True,"completed old diagnostic")
 need(b["all50_pointwise_ideal_p_outer_feasible"] is True and b["pointwise_ideal_p_outer_infeasible_positions"]==[]
 and b["fixed_nonterminal_independent_failure_positions"]==[] and b["actual_FP_Belief_domain_exclusion_admitted"] is False,
 "original pointwise scope")
 need(b["counts"]["states"]==50 and b["counts"]["comparisons"]==190
 and b["counts"]["new_model_head_H_sigmoid_logit_LP_rank_training_DP_weights"]==0,"old finite accounting")
 need(bp["schema"]=="hepta.belief50-pointwise-protocol.v1" and bp["scientific_key"]==OLD_KEY
 and bi["scientific_key"]==OLD_KEY and bi["protocol_sha256"]==sha(d["BELIEF_PROTOCOL"]),"old protocol intent")
 for role in ("HEAD_RESULT","HEAD_ROWS","HEAD_PROTOCOL","Q6","P"):
  x=bp["inputs"][role];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"old input binding "+role)
 need(hr["schema"]=="hepta.current-saved-H-head50-result.v1" and hr["exit_code"]==0
 and hr["qualified_only_as_this_finite_saved_H_head_readback"] is True
 and hr["inputs_unchanged_after_run"] is True and hr["current_head_profile_unchanged"] is True,"completed original head")
 need(hr["protocol_sha256"]==sha(d["HEAD_PROTOCOL"]),"original head protocol")
 need(all(tuple(x)==ROWS for x in (b["frozen_state_positions"],bp["frozen_state_positions"],
 hr["completed_state_positions"],hp["frozen_state_positions"])),"all50 frozen order")
 outpins={x["path"]:x for x in hr["outputs"]}
 for role,name in (("HEAD_OUT4","ACTUAL_HEAD_OUT4.f64le"),("Q6","ACTUAL_SCORES_Q6.f64le"),
 ("P","ACTUAL_BELIEF_P.f64le"),("HEAD_ROWS","ROW_READBACKS.jsonl")):
  x=outpins[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"actual head output binding "+role)
 need(len(d["HEAD_OUT4"])==1600 and len(d["Q6"])==2400 and len(d["P"])==400,"raw full50 extents")
 o=struct.unpack("<200d",d["HEAD_OUT4"]);q=struct.unpack("<300d",d["Q6"]);p=struct.unpack("<50d",d["P"])
 need(all(math.isfinite(v) for v in o+q) and all(math.isfinite(v) and 0<=v<=1 for v in p),"finite saved words")
 records=[json.loads(line) for line in d["HEAD_ROWS"].splitlines()]
 need(len(records)==50 and len(b["all50_rows"])==50,"complete original rows")
 selected=[]
 for k,s in enumerate(ROWS):
  budget();row=records[k];br=b["all50_rows"][k]
  rw_o=d["HEAD_OUT4"][32*k:32*(k+1)];rw_q=d["Q6"][48*k:48*(k+1)];rw_p=d["P"][8*k:8*(k+1)]
  need(row["state_position"]==s==br["state_position"] and row["identity"]==br["identity"],"same state and identity")
  need(row["legal_actions"]==br["legal_actions"] and row["existing_requested_label"]==br["target"]
  and row["observed_lower_index_tie_action"]==br["existing_observed_action"],"same legal/target/observed metadata")
  need(row["out4_f64le_hex"]==[rw_o[j:j+8].hex() for j in range(0,32,8)]
  and row["q6_f64le_hex"]==[rw_q[j:j+8].hex() for j in range(0,48,8)]
  and row["p_f64le_hex"]==rw_p.hex(),"all saved binary64 word bindings")
  need(rw_o[:24]==rw_q[8:32],"saved nonterminal head word provenance")
  need(len(br["fixed_actual_q0_to_q3"])==4
  and [fraction(x) for x in br["fixed_actual_q0_to_q3"]]==[F(v) for v in q[6*k:6*k+4]],"fixed actual Q0..3 binding")
  need(fraction(br["saved_actual_p"])==F(p[k])
  and fraction(br["saved_actual_terminal5"])==F(q[6*k+5]),"saved actual probability/terminal binding")
  interval=br["p_interval"];lo=read_endpoint(interval["lower"]);hi=read_endpoint(interval["upper"])
  need(interval["nonempty"] is True and interval["bounds_nonempty"] is True
  and interval["independent_failures"]==[] and nonempty(lo,hi),"old exact interval nonempty")
  selected.append({"state_position":s,"identity":br["identity"],"target":br["target"],"legal_actions":br["legal_actions"],
  "z":F(o[4*k+3]),"z_f64le_hex":rw_o[24:32].hex(),"saved_actual_p":F(p[k]),
  "lower":lo,"upper":hi,"saved_actual_p_inside_ideal_interval":br["saved_actual_p_inside_ideal_interval"]})
  COUNTS["states"]+=1;COUNTS["saved_logit_words"]+=1
 return selected
def combine(endpoints,lower):
 value=(max if lower else min)(x["value"] for x in endpoints)
 owners=[x for x in endpoints if x["value"]==value]
 return {"value":value,"open":any(x["open"] for x in owners),
 "all_tight_state_positions":sorted(x["state_position"] for x in owners),
 "strict_tight_state_positions":sorted(x["state_position"] for x in owners if x["open"])}
def ordered_relation(x,y):
 return -1 if x<y else (1 if x>y else 0)
def calculate(d,p):
 rows=validate(d);by_position={x["state_position"]:x for x in rows}
 need(p["preregistered_pair"]==PAIR,"unchanged preregistered pair")
 lower_row=by_position[PAIR["lower_state_position"]];upper_row=by_position[PAIR["upper_state_position"]]
 for side,row in (("lower",lower_row),("upper",upper_row)):
  expected=PAIR[side]
  need(row[side]["value"]==fraction(expected) and row[side]["open"]==expected["open"],"fixed pair exact endpoint")
 order=ordered_relation(lower_row["z"],upper_row["z"])
 contradiction=lower_row["lower"]["value"]>upper_row["upper"]["value"] or (
 lower_row["lower"]["value"]==upper_row["upper"]["value"] and
 (lower_row["lower"]["open"] or upper_row["upper"]["open"]))
 pair={"preregistered_specification":PAIR,"lower_state_saved_z":lower_row["z"],"upper_state_saved_z":upper_row["z"],
 "lower_state_saved_z_f64le_hex":lower_row["z_f64le_hex"],"upper_state_saved_z_f64le_hex":upper_row["z_f64le_hex"],
 "lower_z_compared_to_upper_z":order,"lower_saved_p_compared_to_upper_saved_p":ordered_relation(lower_row["saved_actual_p"],upper_row["saved_actual_p"]),
 "lower_endpoint_minus_upper_endpoint":lower_row["lower"]["value"]-upper_row["upper"]["value"],
 "probability_endpoints_conflict_for_this_order":contradiction,
 "nondecreasing_saved_z_reference_contradiction_verified":order<=0 and contradiction,
 "actual_FP_exclusion_admitted":False}
 COUNTS["preregistered_pair_checks"]=1
 ordered=sorted(rows,key=lambda x:(x["z"],x["state_position"]));COUNTS["exact_sorts"]=1
 groups=[]
 for row in ordered:
  if not groups or groups[-1]["z"]!=row["z"]:groups.append({"z":row["z"],"members":[]})
  groups[-1]["members"].append(row)
 reports=[];all_lowers=[];failures=[];equal_z_failures=[]
 for index,group in enumerate(groups):
  budget();members=group["members"]
  lowers=[{"value":x["lower"]["value"],"open":x["lower"]["open"],"state_position":x["state_position"]} for x in members]
  uppers=[{"value":x["upper"]["value"],"open":x["upper"]["open"],"state_position":x["state_position"]} for x in members]
  lo,hi=combine(lowers,True),combine(uppers,False);same_z_possible=nonempty(lo,hi)
  all_lowers.extend(lowers);prefix=combine(all_lowers,True);prefix_possible=nonempty(prefix,hi)
  record={"ordered_group_index":index,"saved_z":group["z"],"state_positions":[x["state_position"] for x in members],
  "group_lower":lo,"group_upper":hi,"equal_z_intersection_nonempty":same_z_possible,
  "prefix_required_lower":prefix,"prefix_vs_current_upper_feasible":prefix_possible}
  reports.append(record)
  if not same_z_possible:equal_z_failures.append(index)
  if not prefix_possible:
   failures.append({"ordered_group_index":index,"current_group_state_positions":record["state_positions"],
   "prefix_lower":prefix,"current_upper":hi,"lower_minus_upper":prefix["value"]-hi["value"],
   "failure_type":"strictly_reversed" if prefix["value"]>hi["value"] else "open_endpoint_collision"})
  COUNTS["equal_z_groups"]+=1;COUNTS["prefix_interval_checks"]+=1
 need(COUNTS["states"]==50 and COUNTS["saved_logit_words"]==50 and 1<=len(groups)<=50
 and COUNTS["prefix_interval_checks"]==len(groups),"fixed finite accounting")
 feasible=not failures
 need(not pair["nondecreasing_saved_z_reference_contradiction_verified"] or not feasible,"preregistered witness agrees with full scan")
 return {"schema":"hepta.belief50-monotone-saved-z-result.v1","scientific_key":KEY,"diagnostic_completed":True,
 "counts":dict(COUNTS),"frozen_state_positions":list(ROWS),"all50_original_order_rows":rows,
 "exact_sorted_state_positions":[x["state_position"] for x in ordered],"all_sorted_groups":reports,
 "equal_z_empty_group_indices":equal_z_failures,"all_prefix_failures":failures,"preregistered_pair":pair,
 "nondecreasing_saved_z_reference_feasible":feasible,"nondecreasing_saved_z_reference_excluded":not feasible,
 "positive_temperature_plus_bias_reference_excluded":not feasible,
 "affine_calibration_existence_verified":False,"shared_original_B49_feasibility_verified":False,
 "actual_FP_Belief_domain_exclusion_admitted":False,"original196_parameter_candidate_created":False,
 "full2288_or_NDU_verified":False,"OOS_evaluation":False,"automatic_retry":False,
 "saved_actual_p_equated_to_ideal_sigmoid_of_saved_z":False,
 "scope":"Same exposed50 fixed actual Q0..3, original labels/masks and old exact p intervals. Decide existence of a nondecreasing real f on the exact saved z anchors, p=f(z) in [0,1], ideal terminal pair (1-2p,2p-1). No actual-FP, shared-B49, affine-existence, NDU or OOS admission."}
def main():
 need(len(sys.argv)==3,"protocol path SHA")
 raw=Path(sys.argv[1]).read_bytes();need(len(raw)<=65536 and sha(raw)==sys.argv[2],"protocol identity")
 p=json.loads(raw);need(p["schema"]=="hepta.belief50-monotone-saved-z-protocol.v1" and p["scientific_key"]==KEY,"scope")
 need(Path(__file__).resolve()==Path(p["worker"]["path"]) and sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"worker identity")
 need(p["frozen_state_positions"]==list(ROWS) and p["maximum_states"]==50 and p["maximum_groups"]==50
 and p["maximum_prefix_interval_checks"]==50 and p["maximum_preregistered_pair_checks"]==1,"fixed finite scope")
 out=Path.cwd().resolve();need(out==Path(p["execution_root"])/"scientific" and not any(out.iterdir()),"fresh output")
 save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"maximum_diagnostics":1,"automatic_retry":False,
 "preregistered_pair":PAIR,"new_model_solver_exp_inverse":0})
 result={"diagnostic_completed":False,"scientific_key":KEY,"actual_FP_Belief_domain_exclusion_admitted":False};code=2
 try:
  observed=limits();d=inputs(p);result.update(calculate(d,p));inputs(p);budget()
  need(Path(sys.argv[1]).read_bytes()==raw,"unchanged protocol")
  result.update(input_pins_unchanged=True,observed_limits=observed);code=0
 except BaseException as e:
  result.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc(),counts=dict(COUNTS))
 result.update(exit_code=code,CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,
 maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 identity=save(out/"RESULT.json",result);print(json.dumps({"diagnostic_completed":result["diagnostic_completed"],"exit_code":code,"result":identity},sort_keys=True),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
