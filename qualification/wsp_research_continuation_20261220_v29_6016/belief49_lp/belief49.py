"""One SAME50 B49-only inner LP and exact F32 posterior; no actual head or training."""
import hashlib,json,math,os,platform,resource,struct,sys,time,traceback,warnings
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-belief49-colab-20261220-v1"
ROWS=(77,121,154,310,357,420,434,448,493,506,646,761,796,876,879,909,922,963,1003,1014,1033,1138,1141,1190,1192,1240,1262,1384,1401,1560,1637,1652,1747,2067,2080,2103,2117,2131,2138,2189,2191,2192,2197,2203,2219,2222,2246,2263,2275,2277)
ROLES={"BP4","R","H50","HEAD_ROWS","Q6","HEAD_RESULT","HEAD_PROTOCOL","BELIEF_RESULT","BELIEF_PROTOCOL","BELIEF_INTENT","DOMAIN_SOURCE","DOMAIN_PROOF"}
COUNTS={"states":0,"original190_comparisons_recomputed":0,"rational_logit_endpoint_requests":0,
"unique_logit_enclosures":0,"atanh_terms_per_enclosure":24,"exact_baseline_logit_dot_products":0,
"exact_candidate_logit_dot_products":0,"LP_calls_started":0,"LP_calls_returned":0,
"F32_candidate_checkpoints_created":0,"actual_model_H_head_sigmoid_log_training_DP_calls":0,
"original_unknown_joint_job_touched":0}
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def budget():
 need(time.process_time()-CPU0<40 and time.monotonic()-WALL0<55,"fixed scientific process budget")
def blob(path,b):
 need(len(b)<=4194304,"bounded output file")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":path.name,"bytes":len(b),"sha256":sha(b)}
def save(path,x):return blob(path,(json.dumps(clean(x),sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def pinned(root,item):
 need(Path(item["name"]).name==item["name"] and item["name"] not in (".",".."),"input leaf")
 path=root/item["name"];need(path.is_file() and not path.is_symlink(),"regular input")
 b=path.read_bytes();need(len(b)==item["bytes"]<=4194304 and sha(b)==item["sha256"],"input pin "+item["name"])
 return b
def load_inputs(p,root):
 need(set(p["files"])==ROLES,"twelve original data roles")
 d={k:pinned(root,x) for k,x in p["files"].items()}
 need(sum(map(len,d.values()))==p["input_data_total_bytes"]<=1048576,"bounded complete inputs")
 return d
def checked_limits():
 expected={resource.RLIMIT_CPU:(45,46),resource.RLIMIT_AS:(1073741824,1073741824),
 resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in expected.items()),"actual scientific limits")
 need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"single affinity/nice")
 need(sys.byteorder=="little" and sys.float_info.radix==2 and sys.float_info.mant_dig==53 and struct.calcsize("d")==8,"little-endian binary64 proposal runtime")
 return {"rlimits":{str(k):list(resource.getrlimit(k)) for k in expected},
 "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0)}
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def validate(d,p):
 head,hwords=tensors(d["BP4"]);ref,rwords=tensors(d["R"])
 need(all(hwords[k]==rwords[k] for k in ("network.w1","network.b1")),"fixed body shared with R")
 need(sha(d["DOMAIN_SOURCE"])=="41cbd97fbb8315b866aaeb1ace1dab4bc35c57ecfdf704b8c136259ea5040a6b","original domain source")
 proof=json.loads(d["DOMAIN_PROOF"]);need(proof["schema"]=="closed2288-exact-necessary-outer-ball-certificate.v1","old original proof identity")
 need(p["radius_squared"]=={"numerator":"16","denominator":"1"},"original full196 radius")
 fixed_old_b=dot(tuple(x-y for x,y in zip(head[3],ref[3])),tuple(x-y for x,y in zip(head[3],ref[3])))
 need(F(16)-fixed_old_b==rat(proof["remaining_Q_radius_squared"]),"same original full196 radius binding")
 br=json.loads(d["BELIEF_RESULT"]);bp=json.loads(d["BELIEF_PROTOCOL"]);bi=json.loads(d["BELIEF_INTENT"])
 hr=json.loads(d["HEAD_RESULT"]);hp=json.loads(d["HEAD_PROTOCOL"])
 need(br["schema"]=="hepta.belief50-pointwise-result.v1" and br["diagnostic_completed"] is True
 and br["exit_code"]==0 and br["input_pins_unchanged"] is True and br["counts"]["states"]==50
 and br["counts"]["comparisons"]==190 and br["all50_pointwise_ideal_p_outer_feasible"] is True,"old complete Belief50")
 need(br["scientific_key"]==bp["scientific_key"]==bi["scientific_key"]=="wsp601614-belief50-pointwise-20261220-v1"
 and bi["protocol_sha256"]==sha(d["BELIEF_PROTOCOL"]),"old interval protocol")
 need(hr["schema"]=="hepta.current-saved-H-head50-result.v1" and hr["exit_code"]==0
 and hr["qualified_only_as_this_finite_saved_H_head_readback"] is True and hr["inputs_unchanged_after_run"] is True
 and hr["current_head_profile_unchanged"] is True and hr["protocol_sha256"]==sha(d["HEAD_PROTOCOL"]),"old actual head qualification")
 need(all(tuple(x)==ROWS for x in (br["frozen_state_positions"],bp["frozen_state_positions"],
 hr["completed_state_positions"],hp["frozen_state_positions"],p["frozen_state_positions"])),"all50 order")
 for role in ("HEAD_RESULT","HEAD_ROWS","HEAD_PROTOCOL","Q6"):
  x=bp["inputs"][role];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"old interval input binding")
 hpins={x["name"]:x for x in hp["files"]};x=hpins["BP4.safetensors"]
 need(x["bytes"]==len(d["BP4"]) and x["sha256"]==sha(d["BP4"]),"original actual BP4")
 x=hpins["CURRENT_H48.f64le"]
 need(x["bytes"]==p["original_full_H"]["bytes"]==878592 and
 x["sha256"]==p["original_full_H"]["sha256"]=="09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f","original current H provenance")
 opins={x["path"]:x for x in hr["outputs"]}
 for role,name in (("HEAD_ROWS","ROW_READBACKS.jsonl"),("Q6","ACTUAL_SCORES_Q6.f64le")):
  x=opins[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"head raw-output binding")
 need(len(d["H50"])==19200 and len(d["Q6"])==2400,"complete selected arrays")
 hs=f64_values(d["H50"]);qs=f64_values(d["Q6"])
 need(len(hs)==2400 and len(qs)==300 and all(abs(v)<=1 for v in hs),"finite exact saved arrays")
 rows=[json.loads(line) for line in d["HEAD_ROWS"].splitlines()]
 need(len(rows)==len(br["all50_rows"])==50,"complete rows")
 selected=[]
 for k,s in enumerate(ROWS):
  budget();r=rows[k];v=br["all50_rows"][k];hraw=d["H50"][384*k:384*(k+1)];qraw=d["Q6"][48*k:48*(k+1)]
  need(r["state_position"]==v["state_position"]==s and r["identity"]==v["identity"],"frozen state identity")
  need(r["saved_H_row_sha256"]==sha(hraw),"exact current H selected row")
  need(r["q6_f64le_hex"]==[qraw[j:j+8].hex() for j in range(0,48,8)],"actual saved Q6 words")
  need(r["legal_actions"]==v["legal_actions"] and r["existing_requested_label"]==v["target"],"original target/mask")
  need([rat(x) for x in v["fixed_actual_q0_to_q3"]]==[F(x) for x in qs[6*k:6*k+4]],"fixed Q0..3")
  it=v["p_interval"];lo,hi=rat(it["lower"]["value"]),rat(it["upper"]["value"])
  need(it["nonempty"] is True and it["independent_failures"]==[] and 0<=lo<=hi<=1,"old nonempty pointwise interval")
  need(type(it["lower"]["open"]) is bool and type(it["upper"]["open"]) is bool,"tie endpoint flags")
  selected.append({"state_position":s,"identity":v["identity"],"target":v["target"],"legal_actions":v["legal_actions"],
  "h":tuple(F(x) for x in hs[48*k:48*(k+1)])+(F(1),),
  "lower":lo,"upper":hi,"lower_open":it["lower"]["open"],"upper_open":it["upper"]["open"],
  "saved_z_f64le_hex":r["out4_f64le_hex"][3]})
  COUNTS["states"]+=1
 return head,ref,selected
def geometry(head,ref,rows):
 qdiff=tuple(a-b for x,y in zip(head[:3],ref[:3]) for a,b in zip(x,y))
 fixed_q=dot(qdiff,qdiff);rho2=F(16)-fixed_q;b0=head[3];center=ref[3]
 by={r["state_position"]:r for r in rows};i,j=by[2277],by[2117]
 need(i["lower"]==F(10079965461623701,18014398509481984) and i["lower_open"]
 and j["upper"]==F(79476484504182513,144115188075855872) and not j["upper_open"],"preregistered pair endpoints")
 delta=i["lower"]-j["upper"];need(delta==F(1163239188807095,144115188075855872)>0,"fixed positive interval gap")
 d=tuple(a-b for a,b in zip(i["h"],j["h"]));need(d[-1]==0,"bias cancellation")
 d2=dot(d,d);d1=sum(map(abs,d),F(0));db=dot(d,b0);dr=dot(d,center);required=4*delta
 R=required-db
 excluded=fixed_q>16
 reason="FIXED_Q_OUTSIDE_ORIGINAL_R4" if excluded else None
 if not excluded:
  threshold=required-dr
  if threshold>=0 and threshold*threshold>=rho2*d2:
   excluded=True;reason="STRICT_TWO_ROW_LIPSCHITZ_SUPPORT_EXCLUDED"
 result={"fixed_Q147_distance_to_R_squared":fixed_q,"available_B49_radius_squared":rho2,
 "B49_center":center,"B49_original":b0,"pair_d_including_zero_bias":d,
 "pair_d_norm_squared":d2,"pair_d_L1_norm":d1,"pair_exact_d_dot_b0":db,"pair_exact_d_dot_RB":dr,
 "pair_probability_gap":delta,"required_strict_logit_gap":required,"necessary_d_dot_deltaB_strict_lower":R,
 "positive_L2_deltaB_squared_strict_lower":R*R/d2 if R>0 and d2 else None,
 "positive_Linf_deltaB_strict_lower":R/d1 if R>0 and d1 else None,
 "ideal_B49_within_R4_excluded":excluded,"exclusion_reason":reason,"actual_FP_exclusion_admitted":False}
 return result
def make_inner(rows,b0,center,geometry_result):
 ETA=F(1,2);MU=F(1,65536)
 eps=tuple(rn32_error_bound(abs(x)+ETA) for x in b0)
 d0=tuple(x-y for x,y in zip(b0,center));base196=geometry_result["fixed_Q147_distance_to_R_squared"]+dot(d0,d0)
 norm_reserve=sum((2*(abs(d0[k])+ETA)*eps[k]+eps[k]*eps[k] for k in range(49)),F(0))
 log2=atanh_log_interval(F(2),24);cache={};bounds=[];impossible=[]
 for row in rows:
  budget();lo,hi=row["lower"],row["upper"];lower,upper=F(-700),F(700);details={}
  if lo==1 or hi==0:
   impossible.append({"state_position":row["state_position"],"reason":"FINITE_IDEAL_SIGMOID_ENDPOINT_UNREACHABLE"})
  for side,prob in (("lower",lo),("upper",hi)):
   if 0<prob<1:
    COUNTS["rational_logit_endpoint_requests"]+=1
    if prob not in cache:
     cache[prob]=logit_interval(prob,log2);COUNTS["unique_logit_enclosures"]+=1
    interval=cache[prob];details[side]=interval
    if side=="lower":lower=max(lower,interval["upper"]+MU)
    else:upper=min(upper,interval["lower"]-MU)
  reserve=sum((abs(h)*e for h,e in zip(row["h"],eps)),F(0))
  if lower>upper:impossible.append({"state_position":row["state_position"],"reason":"FIXED_MARGIN_INNER_INTERVAL_EMPTY"})
  z0=dot(row["h"],b0);COUNTS["exact_baseline_logit_dot_products"]+=1
  bounds.append({"state_position":row["state_position"],"h":row["h"],"inner_lower_after_storage":lower,
  "inner_upper_after_storage":upper,"pre_round_lower":lower+reserve,"pre_round_upper":upper-reserve,
  "RN32_logit_reserve":reserve,"exact_baseline_logit":z0,"logit_endpoint_enclosures":details,
  "original_lower_open":row["lower_open"],"original_upper_open":row["upper_open"]})
  if lower+reserve>upper-reserve:impossible.append({"state_position":row["state_position"],"reason":"RN32_RESERVED_INNER_INTERVAL_EMPTY"})
 constraints=[]
 def add(kind,owner,a,b):constraints.append({"kind":kind,"owner":owner,"a":a,"b":b})
 for row in bounds:
  h=row["h"];z0=row["exact_baseline_logit"]
  add("lower",row["state_position"],{k:-x for k,x in enumerate(h) if x},z0-row["pre_round_lower"])
  add("upper",row["state_position"],{k:x for k,x in enumerate(h) if x},row["pre_round_upper"]-z0)
 for k in range(49):
  add("absolute_positive",k,{k:F(1),49+k:F(-1)},F(0))
  add("absolute_negative",k,{k:F(-1),49+k:F(-1)},F(0))
  add("Linf_epigraph",k,{49+k:F(1),98:F(-1)},F(0))
 ball={k:2*x for k,x in enumerate(d0) if x};ball.update({49+k:ETA for k in range(49)})
 add("original_full196_inner_ball",None,ball,F(16)-base196-norm_reserve)
 need(len(constraints)==248 and len(bounds)==50 and COUNTS["rational_logit_endpoint_requests"]<=100,"fixed LP sizes")
 return {"ETA":ETA,"MU":MU,"epsilon49":eps,"old_full196_norm_squared":base196,
 "norm_storage_reserve":norm_reserve,"log2_enclosure":log2,
 "endpoint_unique_count":len(cache),"bounds":bounds,"constraints":constraints,"inner_empty_reasons":impossible}
def run_lp(inner,out):
 budget()
 import numpy as np
 import scipy
 from scipy.optimize import linprog
 options={"presolve":True,"time_limit":12.0,"maxiter":10000,"primal_feasibility_tolerance":1e-9,
 "dual_feasibility_tolerance":1e-9,"threads":1}
 A=np.zeros((248,99),dtype=np.float64);rhs=np.empty(248,dtype=np.float64)
 for i,row in enumerate(inner["constraints"]):
  for k,v in row["a"].items():A[i,k]=float(v)
  rhs[i]=float(row["b"])
 c=np.zeros(99,dtype=np.float64);c[98]=1.0
 vb=[(-0.5,0.5)]*49+[(0.,0.5)]*50
 need(np.isfinite(A).all() and np.isfinite(rhs).all(),"finite proposal matrices")
 matrix=out/"LP_LITERAL_INPUT.npz"
 with matrix.open("xb") as f:np.savez(f,A_ub=A,b_ub=rhs,c=c,bounds=np.asarray(vb,dtype=np.float64))
 matrix_raw=matrix.read_bytes();need(len(matrix_raw)<=4194304,"bounded literal LP")
 profile={"python":sys.version,"platform":platform.platform(),"numpy":np.__version__,"scipy":scipy.__version__,
 "float_info":str(sys.float_info),"environment_threads":{k:os.environ.get(k) for k in
 ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}}
 save(out/"LP_INTENT.json",{"scientific_key":KEY,"maximum_linprog_calls":1,"maximum_candidate_checkpoints":1,
 "method":"highs-ds","options":options,"variables":99,"constraints":248,
 "literal_matrix":{"bytes":len(matrix_raw),"sha256":sha(matrix_raw)},"profile":profile,
 "minimum_Linf_optimality_not_exactly_certified":True,"automatic_retry":False})
 COUNTS["LP_calls_started"]+=1
 started=time.monotonic();cpu=time.process_time()
 with warnings.catch_warnings(record=True) as captured:
  warnings.simplefilter("always")
  result=linprog(c,A_ub=A,b_ub=rhs,bounds=vb,method="highs-ds",options=options)
 COUNTS["LP_calls_returned"]+=1
 elapsed={"wall_seconds":time.monotonic()-started,"CPU_seconds":time.process_time()-cpu}
 x=None if result.x is None else np.asarray(result.x,dtype=np.float64)
 valid=x is not None and x.shape==(99,) and np.isfinite(x).all()
 obj={"status":int(result.status),"success":bool(result.success),"message":str(result.message),
 "nit":None if result.nit is None else int(result.nit),"fun":None if result.fun is None or not math.isfinite(float(result.fun)) else float(result.fun),
 "finite_99_vector_available":bool(valid),"solver_x_f64le_hex":None if not valid else x.tobytes().hex(),
 "warnings":[{"type":type(w.message).__name__,"text":str(w.message)} for w in captured],
 "cost":elapsed,"solver_optimality_exactly_verified":False,"automatic_retry":False}
 save(out/"LP_RESULT.json",obj);budget()
 return obj,None if not valid else f64_values(x.tobytes())
def posterior(d,head,ref,rows,inner,x,out):
 budget();raw_b=tuple(v+x[k] for k,v in enumerate(head[3]))
 candidate,stored=patch_b49(d["BP4"],raw_b)
 identity=blob(out/"CANDIDATE_B49.safetensors",candidate);COUNTS["F32_candidate_checkpoints_created"]+=1
 candidate_head,_=tensors(candidate)
 need(candidate_head[:3]==head[:3],"Q147 unchanged")
 deltas=tuple(a-b for a,b in zip(stored,head[3]))
 qdiff=tuple(a-b for arow,brow in zip(candidate_head,ref) for a,b in zip(arow,brow))
 norm2=dot(qdiff,qdiff);all_rows=[];passed=norm2<=16
 for row,bound in zip(rows,inner["bounds"]):
  budget();z=dot(row["h"],stored);COUNTS["exact_candidate_logit_dot_products"]+=1
  ok=bound["inner_lower_after_storage"]<=z<=bound["inner_upper_after_storage"] and -700<=z<=700
  passed=passed and ok
  all_rows.append({"state_position":row["state_position"],"exact_stored_logit":z,
  "lower":bound["inner_lower_after_storage"],"upper":bound["inner_upper_after_storage"],
  "passes_fixed_margin_ideal_inner_interval":ok,"clip_inactive_or_endpoint":-700<=z<=700})
 exact_lp=[]
 for k,row in enumerate(inner["constraints"]):
  residual=row["b"]-sum((v*x[j] for j,v in row["a"].items()),F(0))
  if residual<0:exact_lp.append({"constraint_index":k,"kind":row["kind"],"owner":row["owner"],"slack":residual})
 bounds_ok=all(abs(x[k])<=inner["ETA"] for k in range(49)) and all(0<=x[k]<=inner["ETA"] for k in range(49,99))
 quant_ok=all(abs(stored[k]-raw_b[k])<=inner["epsilon49"][k] for k in range(49))
 result={"candidate":identity,"non_B_checkpoint_bytes_unchanged":True,"Q147_checkpoint_words_unchanged":True,
 "full196_L2_to_original_R_squared":norm2,"original_R4_norm_gate_passed":norm2<=16,
 "all50_post_round_exact_inner_intervals_passed":all(x["passes_fixed_margin_ideal_inner_interval"] for x in all_rows),
 "ideal_same50_original_R4_feasibility_verified":bool(passed),
 "raw_solver_vector_in_frozen_bounds":bounds_ok,"all_exact_unrounded_planning_inequalities_passed":not exact_lp,
 "unrounded_planning_violations":exact_lp,"actual_RN32_errors_within_reserved_bounds":quant_ok,
 "actual_stored_B49_delta_from_BP4":deltas,"B49_delta_Linf":max(map(abs,deltas)),
 "B49_delta_L2_squared":dot(deltas,deltas),"all50_exact_posterior_rows":all_rows,
 "minimum_Linf_optimality_exactly_verified":False,"actual_FP_head_or_action_quality_verified":False,
 "actual_head_calls":0,"full2288_or_NDU_verified":False,"OOS_evaluation":False,"deployment_eligible":False}
 save(out/"CANDIDATE_EXACT_POSTERIOR.json",result)
 return result
def calculate(d,p,out):
 head,ref,rows=validate(d,p);g=geometry(head,ref,rows);save(out/"GEOMETRY_PREFLIGHT.json",g)
 if g["ideal_B49_within_R4_excluded"]:
  return {"status":"IDEAL_B49_R4_EXCLUDED_BY_PREREGISTERED_GEOMETRY","geometry":g,
  "ideal_same50_original_R4_feasibility_verified":False,"ideal_B49_within_R4_excluded":True}
 inner=make_inner(rows,head[3],ref[3],g)
 save(out/"LOGIT_INNER_PROTOCOL_RESULT.json",{k:v for k,v in inner.items() if k!="constraints"})
 if inner["inner_empty_reasons"]:
  return {"status":"FIXED_PRECISION_MARGIN_INNER_DOMAIN_EMPTY_NO_LP","geometry":g,
  "inner_empty_reasons":inner["inner_empty_reasons"],"ideal_same50_original_R4_feasibility_verified":False,
  "ideal_B49_within_R4_excluded":False}
 lp,x=run_lp(inner,out)
 if x is None:
  return {"status":"ONE_LP_RETURNED_NO_FINITE_VECTOR_UNQUALIFIED","geometry":g,"LP":lp,
  "ideal_same50_original_R4_feasibility_verified":False,"ideal_B49_within_R4_excluded":False}
 post=posterior(d,head,ref,rows,inner,x,out)
 return {"status":"F32_IDEAL_SAME50_R4_CANDIDATE_VERIFIED" if post["ideal_same50_original_R4_feasibility_verified"] else
 "ONE_F32_CANDIDATE_REJECTED_BY_EXACT_POSTERIOR","geometry":g,"LP":lp,"candidate_posterior":post,
 "ideal_same50_original_R4_feasibility_verified":post["ideal_same50_original_R4_feasibility_verified"],
 "ideal_B49_within_R4_excluded":False}
def main():
 global F,clean,rat,tensors,f64_values,atanh_log_interval,logit_interval,rn32_error_bound,patch_b49
 need(len(sys.argv)==3,"protocol path SHA")
 path=Path(sys.argv[1]);raw=path.read_bytes();need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen protocol")
 p=json.loads(raw);need(p["schema"]=="hepta.belief49-same50-inner-program.v1" and p["scientific_key"]==KEY,"fixed scientific problem")
 root=path.parent.resolve();need(Path(__file__).resolve()==root/p["worker"]["name"],"fixed worker")
 need(sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"worker pin")
 helper=pinned(root,p["numeric_helper"]);namespace={"__name__":"_pinned_exact_numeric"}
 exec(compile(helper,"pinned_exact_numeric","exec"),namespace)
 for key in ("F","clean","rat","tensors","f64_values","atanh_log_interval","logit_interval","rn32_error_bound","patch_b49"):globals()[key]=namespace[key]
 need(p["N"]==24 and p["ETA"]=={"numerator":"1","denominator":"2"} and
 p["MU"]=={"numerator":"1","denominator":"65536"} and p["maximum_LP_calls"]==1 and p["actual_head_budget_in_this_phase"]==0,"frozen planning parameters")
 out=Path.cwd().resolve();need(out.name=="scientific" and not any(out.iterdir()),"fresh scientific directory")
 def audit(event,args):
  if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.exec","os.fork","os.forkpty"):
   raise PermissionError("scientific worker network/child not allowed")
 sys.addaudithook(audit)
 save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"maximum_LP_calls":1,
 "maximum_F32_candidate_checkpoints":1,"maximum_actual_head_calls":0,"automatic_retry":False})
 result={"scientific_completed":False,"scientific_key":KEY};code=2
 try:
  observed=checked_limits();method=pinned(root,p["method"]);d=load_inputs(p,root);result.update(calculate(d,p,out));load_inputs(p,root);budget()
  need(pinned(root,p["method"])==method and checked_limits()==observed,"method and resource gate unchanged")
  need(path.read_bytes()==raw and sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"protocol/worker unchanged")
  need(pinned(root,p["numeric_helper"])==helper,"numeric helper unchanged")
  result.update(scientific_completed=True,input_sources_unchanged=True,observed_limits=observed);code=0
 except BaseException as e:result.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
 result.update(schema="hepta.belief49-same50-inner-result.v1",exit_code=code,counts=dict(COUNTS),
 CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 actual_FP_Belief_domain_exclusion_admitted=False,actual_FP_head_or_action_quality_verified=False,
 full2288_or_NDU_verified=False,OOS_evaluation=False,deployment_eligible=False,automatic_retry=False)
 pin=save(out/"RESULT.json",result)
 print(json.dumps({"scientific_completed":result["scientific_completed"],"status":result.get("status"),
 "exit_code":code,"result":pin,"counts":COUNTS},sort_keys=True),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
