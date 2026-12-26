"""One exact saved-lambda RHS transfer; no solver/model/endpoint/original-dual replay."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,stat,struct,sys,time,traceback
sys.dont_write_bytecode=True
KEY="wsp601614-b49-savedlambda-outer-20261220-v1"
OLDKEY="wsp601614-belief49-protected2271-qp-20261220-v1"
CPU0=time.process_time();WALL0=time.monotonic()
COUNTS=dict(multiplier_words_decoded=0,stored_reserve_rows_read=0,saved_lambda_pair_sums=0,
weighted_reserve_products=0,stored_B0_absolute_values=0,saved_probability_endpoints_read=0,
preset_dual_transfers_completed=0,original_dual_recomputations=0,
original_At_lambda_or_norm_recomputations=0,H_dot_products=0,endpoint_log_or_exp_evaluations=0,
solver_calls=0,model_Actor_DP_training_calls=0,new_candidates=0)
DATA_ROLES={"INNER_ROWS","ENDPOINTS","MULTIPLIERS","EVIDENCE"}
EVIDENCE_ROLES={"ROOT_DUAL_REVIEW","RAW_DUAL_REVIEW","GEOMETRY","QP_RESULT",
"CONTINUATION_RESULT","CONTINUATION_PROTOCOL","FIRST_PREFIX_RESULT","PREFIX_BOUNDS",
"INNER_SUMMARY","SELECTION","POINTWISE_SUMMARY","PROTECTED_SOURCE","QP_SOURCE",
"CONTINUATION_SOURCE","ROOT_DUAL_SOURCE","NATIVE_METHOD","ROOT_NATIVE_REVIEW","ROOT_DUAL_METHOD",
"NATIVE_HIA_SOURCE","NATIVE_CONSTANTS","NATIVE_BOUND_RESULT","NATIVE_PROFILE","NATIVE_QUALIFICATION"}
TOTAL_OUTPUT=0;DENIALS=[]
def need(x,m):
 if not x:raise ValueError(m)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def budget():
 need(time.process_time()-CPU0<4,"worker CPU4 soft gate")
 need(time.monotonic()-WALL0<10,"worker wall10 soft gate")
def rat(obj):
 if isinstance(obj,dict):n,d=obj["numerator"],obj["denominator"]
 else:
  need(isinstance(obj,list) and len(obj)==2,"rational pair shape");n,d=obj
 need(isinstance(n,str) and isinstance(d,str) and len(n)<=2000 and len(d)<=2000,"bounded rational text")
 q=F(int(n),int(d));need(d==str(q.denominator) and n==str(q.numerator),"canonical positive denominator")
 return q
def enc(q):return {"numerator":str(q.numerator),"denominator":str(q.denominator)}
def clean(x):
 if isinstance(x,F):return enc(x)
 if isinstance(x,dict):return {str(k):clean(v) for k,v in x.items()}
 if isinstance(x,(list,tuple)):return [clean(v) for v in x]
 return x
def append_file(stream,raw,cap):
 global TOTAL_OUTPUT
 need(len(raw)<=cap and TOTAL_OUTPUT+len(raw)<=3500000,"output budget/final receipt reserve")
 stream.write(raw);TOTAL_OUTPUT+=len(raw)
def save(path,obj,cap=131072):
 global TOTAL_OUTPUT
 raw=(json.dumps(clean(obj),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 need(len(raw)<=cap and TOTAL_OUTPUT+len(raw)<=4194304,"bounded output")
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 TOTAL_OUTPUT+=len(raw);return {"path":path.name,"bytes":len(raw),"sha256":sha(raw)}
def pinned(root,item):
 name=item["name"]
 need(isinstance(name,str) and Path(name).name==name and name not in (".",".."),"input leaf")
 path=root/name;info=path.lstat()
 need(stat.S_ISREG(info.st_mode) and not path.is_symlink(),"regular input")
 need(info.st_size==item["bytes"]<=4194304,"input size")
 raw=path.read_bytes();need(sha(raw)==item["sha256"],"input identity "+name);return raw
def limits():
 checks=((resource.RLIMIT_CPU,(5,6)),(resource.RLIMIT_AS,(256<<20,256<<20)),
 (resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0)))
 need(all(resource.getrlimit(k)==v for k,v in checks),"resource envelope")
 need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"one CPU/nice15")
 return {"rlimits":{str(k):list(resource.getrlimit(k)) for k,v in checks},
 "affinity":sorted(os.sched_getaffinity(0)),"nice":15,"no_aggregate_cgroup_claim":True}
def install_guard(output):
 output=output.resolve()
 def inside(name):
  if isinstance(name,int):return True
  try:return Path(name).resolve().is_relative_to(output)
  except (TypeError,ValueError):return False
 def audit(event,args):
  bad=event.startswith(("socket.","subprocess.")) or event in {
  "os.system","os.fork","os.forkpty","os.posix_spawn","os.spawn","ctypes.dlopen","ctypes.dlsym","pty.spawn"}
  if event=="open" and args:
   mode=args[1] if len(args)>1 else None;flags=args[2] if len(args)>2 else 0
   writing=(isinstance(mode,str) and any(c in mode for c in "wax+")) or (
   isinstance(flags,int) and bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)))
   bad=bad or (writing and not inside(args[0]))
  if event in {"os.remove","os.rmdir","os.mkdir","os.rename","os.link","os.symlink","os.truncate"}:
   bad=bad or any(not inside(x) for x in args[:2] if isinstance(x,(str,bytes)))
  if bad:
   DENIALS.append({"event":event});raise PermissionError("worker denies "+event)
 sys.addaudithook(audit)
def decode_f64_word(word):
 sign=word>>63;exponent=(word>>52)&2047;fraction=word&((1<<52)-1)
 need(exponent!=2047,"finite saved lambda")
 if exponent==0:q=F(fraction,1<<1074)
 else:
  mantissa=(1<<52)|fraction;shift=exponent-1023-52
  q=F(mantissa<<shift) if shift>=0 else F(mantissa,1<<(-shift))
 return -q if sign else q
def unpack_evidence(raw,p):
 bundle=json.loads(raw)
 need(bundle["schema"]=="hepta.b49-savedlambda-outer-evidence.v1" and set(bundle["objects"])==EVIDENCE_ROLES,"original evidence set")
 blobs={}
 for role,item in bundle["objects"].items():
  need(item["encoding"]=="utf8" and isinstance(item["body"],str),"original UTF8")
  body=item["body"].encode();spec=p["evidence_pins"][role]
  need(len(body)==item["bytes"]==spec["bytes"]<=131072 and sha(body)==item["sha256"]==spec["sha256"],"evidence pin "+role)
  blobs[role]=body
 return blobs
def calculate(data,blobs,p,out):
 budget()
 objects={role:json.loads(blobs[role]) for role in (
 "ROOT_DUAL_REVIEW","RAW_DUAL_REVIEW","GEOMETRY","QP_RESULT","CONTINUATION_RESULT",
 "CONTINUATION_PROTOCOL","FIRST_PREFIX_RESULT","PREFIX_BOUNDS","INNER_SUMMARY","SELECTION","POINTWISE_SUMMARY")}
 root=objects["ROOT_DUAL_REVIEW"];raw=objects["RAW_DUAL_REVIEW"];geom=objects["GEOMETRY"]
 qp=objects["QP_RESULT"];current=objects["CONTINUATION_RESULT"];old=objects["CONTINUATION_PROTOCOL"]
 first=objects["FIRST_PREFIX_RESULT"];summary=objects["INNER_SUMMARY"]
 selection=objects["SELECTION"];point=objects["POINTWISE_SUMMARY"]
 need(root["schema"]=="hepta.root.saved4640-dual-independent-review.v1" and root["passed"] is True,"root exact review")
 need(root["constraint_rows"]==4640 and root["states"]==2271 and root["original_negative_multiplier_count"]==0,"same root rows/nonnegative lambda")
 need(all(root[k] is True for k in ("same_exact_At_lambda49","same_exact_lambda_dot_b","same_exact_dual")),"completed root identity replay")
 need(old["scientific_key"]==current["scientific_key"]==OLDKEY and current["scientific_completed"] is True and current["exit_code"]==0,"completed continuation")
 need(current["input_source_pins_unchanged"] is True and current["counts"]["QP_calls_started"]==current["counts"]["QP_calls_returned"]==1,"single QP")
 need(current["counts"]["actual_model_body_head_clip_exp_sigmoid_calls"]==0 and current["counts"]["new_logit_enclosures"]==0,"prior scope")
 need(first["scientific_key"]==OLDKEY and first["counts"]["QP_calls_started"]==0
 and first["counts"]["exact_baseline_logit_dot_products"]==2271
 and first["counts"]["exact_storage_error_rows_checked"]==2271
 and first["counts"]["reused_logit_enclosures"]==2914,"completed pre-solver validation prefix")
 need(summary["inner_failure_count"]==0 and summary["unique_endpoint_enclosures"]==2914
 and summary["N"]==24 and summary["dyadic_scale_exponent"]==80,"original enclosure construction")
 mu=rat(summary["MU"]);eta=rat(summary["ETA"]);width=F(1,1<<64)
 need(mu==F(1,65536) and eta==F(1,2),"original logit MU/ETA")
 need(point["all2271_pointwise_reference_p_intervals_nonempty"] is True
 and point["all_identical_H_group_intersections_nonempty"] is True,"original pointwise/alias preflight")
 native_profile=json.loads(blobs["NATIVE_PROFILE"])
 native_qualification=json.loads(blobs["NATIVE_QUALIFICATION"])
 native_bounds=json.loads(blobs["NATIVE_BOUND_RESULT"])
 need(native_bounds["passed"] is True and native_qualification["passed"] is True,"retained native proof/qualification")
 need(native_profile["source_sha256"]==sha(blobs["NATIVE_HIA_SOURCE"])
 and native_profile["kernel_sha256"]==native_qualification["kernel_sha256"]==p["native_contract"]["kernel_sha256"],"specified native source/kernel identity")
 need(native_profile["probability_absolute_bound"]=="2^-47 relative to ideal sigmoid at this native clipped logit"
 and native_profile["terminal_absolute_bound"]=="2^-46 relative to ideal terminal at this native clipped logit","native theorem reference object")
 root_inputs={(x["bytes"],x["sha256"]) for x in root["inputs"]}
 for role in ("RAW_DUAL_REVIEW","GEOMETRY","QP_RESULT","CONTINUATION_PROTOCOL"):
  need((len(blobs[role]),sha(blobs[role])) in root_inputs,"root provenance "+role)
 for role in ("INNER_ROWS","MULTIPLIERS"):
  need((len(data[role]),sha(data[role])) in root_inputs,"root data "+role)
 for role,oldrole in (("INNER_ROWS","INNER_ROWS"),("ENDPOINTS","ENCLOSURES")):
  item=old["files"][oldrole]
  need(item["bytes"]==len(data[role]) and item["sha256"]==sha(data[role]),"old data "+role)
 for role,oldrole in (("INNER_SUMMARY","INNER_SUMMARY"),("SELECTION","SELECTION")):
  item=old["files"][oldrole]
  need(item["bytes"]==len(blobs[role]) and item["sha256"]==sha(blobs[role]),"old evidence "+role)
 hpin=old["files"]["H2288"]
 need((hpin["bytes"],hpin["sha256"]) in root_inputs and hpin["sha256"]==p["fixed_model_domain"]["H48_sha256"],"same H proof; no decode")
 need(old["files"]["BP4"]["sha256"]==p["fixed_model_domain"]["BP4_sha256"]
 and old["files"]["R"]["sha256"]==p["fixed_model_domain"]["R_sha256"],"same full196 domain")
 need(qp["raw_multipliers"]["bytes"]==len(data["MULTIPLIERS"])==37120
 and qp["raw_multipliers"]["sha256"]==sha(data["MULTIPLIERS"]),"original multiplier bytes")
 saved_g=rat(root["dual"]);radius=rat(root["available_B49_radius_squared"])
 need(saved_g==rat(raw["exact_dual_objective_lower_bound"])
 and radius==rat(geom["available_B49_radius_squared"]),"reuse g/radius, no reconstruction")
 positions=selection["selected_positions"]
 need(len(positions)==2271 and positions==sorted(set(positions)) and all(isinstance(x,int) and 0<=x<2288 for x in positions),"original order")
 lam=[]
 for (word,) in struct.iter_unpack("<Q",data["MULTIPLIERS"]):
  value=decode_f64_word(word);need(value>=0,"no changing saved lambda")
  lam.append(value);COUNTS["multiplier_words_decoded"]+=1
 need(len(lam)==4640,"all multiplier words")
 b0=[rat(x) for x in geom["B49_original"]];need(len(b0)==49,"original B49")
 S=F(0)
 for value in b0:S+=abs(value)+eta;COUNTS["stored_B0_absolute_values"]+=1
 clip_covered=S<700
 rowbytes=data["INNER_ROWS"].splitlines();need(len(rowbytes)==2271,"full INNER_ROWS")
 total_lambda=F(0);weighted_reserve=F(0)
 with (out/"RHS_TRANSFER_TERMS.jsonl").open("xb") as stream:
  for index,record in enumerate(rowbytes):
   if index%32==0:budget()
   row=json.loads(record);need(row["s"]==positions[index],"state row/lambda adjacency")
   reserve=rat(row["RN32_reserve"]);need(reserve>=0,"nonnegative original reserve")
   lower,upper=lam[2*index:2*index+2];pair_sum=lower+upper;term=pair_sum*reserve
   total_lambda+=pair_sum;weighted_reserve+=term
   COUNTS["stored_reserve_rows_read"]+=1;COUNTS["saved_lambda_pair_sums"]+=1;COUNTS["weighted_reserve_products"]+=1
   item={"state_position":row["s"],"constraint_rows":[2*index,2*index+1],
   "lambda_lower":lower,"lambda_upper":upper,"reserve":reserve,"weighted_reserve":term}
   record_raw=(json.dumps(clean(item),sort_keys=True,separators=(",",":"))+"\n").encode()
   append_file(stream,record_raw,2048)
  stream.flush();os.fsync(stream.fileno())
 alpha=None;alpha_sources=[]
 endpoints=data["ENDPOINTS"].splitlines();need(len(endpoints)==2914,"all saved interior endpoints")
 for index,record in enumerate(endpoints):
  if index%64==0:budget()
  row=json.loads(record);prob=rat(row["p"]);need(0<prob<1,"original interior probability")
  distance=min(prob,1-prob)
  if alpha is None or distance<alpha:alpha=distance;alpha_sources=[index]
  elif distance==alpha:alpha_sources.append(index)
  COUNTS["saved_probability_endpoints_read"]+=1
 need(alpha is not None and 0<alpha<=F(1,2),"inverse-logit distance domain")
 domains=[]
 def transfer(name,extra,necessary,scope):
  loss=weighted_reserve+extra*total_lambda;bound=saved_g-loss;gap=2*bound-radius
  domains.append({"name":name,"computed":True,"RHS_addition":"row_reserve + common_extra",
  "common_extra":extra,"lambda_dot_RHS_relaxation":loss,"dual_lower_bound":bound,
  "strict_radius_exclusion_gap":gap,"strict_relaxed_domain_excluded":gap>0,
  "stated_target_necessary_inclusion_established":necessary,"stated_target_domain_excluded":necessary and gap>0,"scope":scope})
  COUNTS["preset_dual_transfers_completed"]+=1
 transfer("A_saved_inward_cuts_without_storage_reserve",F(0),True,
 "same stored positive-MU inward cuts and eta box; not all ideal targets")
 transfer("B_exact_positive_MU_necessary_outer",width,clip_covered,
 "saved-Q exact sigmoid positive logit MU target in original eta/R4")
 transfer("C_zero_margin_first_legal_necessary_outer",width+mu,clip_covered,
 "saved-Q exact sigmoid original first-legal target; strict endpoints only relaxed")
 u=F(1,1<<53);underflow=F(1,1<<1075);den=1-97*u
 Ez=(97*u*S+97*underflow)/den
 probability_relaxation=F(1,1<<47)+Ez/4
 inverse_valid=0<probability_relaxation<alpha;K=None
 if inverse_valid:
  a=alpha-probability_relaxation;K=probability_relaxation/(a*(1-a))
  transfer("N_specified_native_B49_fixed_savedQ_necessary_outer",width+mu+K,clip_covered,
  "specified qualified native B49 chain, fixed saved Q0..3, original H/eta/R4; not NumPy")
 else:
  domains.append({"name":"N_specified_native_B49_fixed_savedQ_necessary_outer","computed":False,
  "reason":"uniform inverse-logit domain requires d < alpha",
  "stated_target_necessary_inclusion_established":False,"stated_target_domain_excluded":False})
 need(COUNTS["multiplier_words_decoded"]==4640 and COUNTS["stored_reserve_rows_read"]==2271
 and COUNTS["saved_probability_endpoints_read"]==2914 and COUNTS["stored_B0_absolute_values"]==49,
 "complete fixed counts")
 budget()
 return {"reused_original_g":saved_g,"reused_available_B49_radius_squared":radius,
 "logit_MU":mu,"endpoint_width_ceiling":width,"original_eta":eta,
 "logit_row_lambda_sum":total_lambda,"weighted_original_reserve":weighted_reserve,
 "box_rows_with_zero_RHS_relaxation":98,"candidate_uniform_L1_bound_S":S,
 "all_exact_reference_logits_inside_clip":clip_covered,"native_gamma97_head_error_bound":Ez,
 "native_terminal_probability_relaxation_d":probability_relaxation,
 "saved_endpoint_edge_distance_alpha":alpha,"alpha_source_line_indices":alpha_sources,
 "native_uniform_inverse_domain_valid":inverse_valid,"native_inverse_logit_relaxation_K":K,
 "domains":domains,"native_fixed_savedQ_theorem_domain_excluded":domains[-1]["stated_target_domain_excluded"],
 "raw_original_dual_recomputed":False}
def main():
 need(len(sys.argv)==5,"protocol, protocol SHA, input root, output root")
 proto=Path(sys.argv[1]).resolve();root=Path(sys.argv[3]).resolve();out=Path(sys.argv[4]).resolve()
 raw=proto.read_bytes();need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen protocol identity")
 p=json.loads(raw)
 need(p["schema"]=="hepta.b49-savedlambda-outer-protocol.v1" and p["scientific_key"]==KEY,"fixed independent key")
 need(set(p["inputs"])==DATA_ROLES and out.is_dir() and not out.is_symlink(),"input roles/output")
 source=Path(__file__).read_bytes()
 need(len(source)==p["worker"]["bytes"] and sha(source)==p["worker"]["sha256"],"worker identity")
 observed=limits();install_guard(out)
 complete=False;error=None;answer=None;input_ok=False
 try:
  save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"limits":observed,
  "data_pins":p["inputs"],"maximum_diagnostics":1,"solver_or_model_calls":0,"automatic_retry":False})
  data={role:pinned(root,item) for role,item in p["inputs"].items()}
  need(sum(map(len,data.values()))==p["input_data_total_bytes"]<=4194304,"small complete input set")
  blobs=unpack_evidence(data["EVIDENCE"],p);answer=calculate(data,blobs,p,out)
  for role,item in p["inputs"].items():need(pinned(root,item)==data[role],"inputs unchanged "+role)
  need(proto.read_bytes()==raw,"protocol unchanged")
  input_ok=True;complete=True
 except BaseException as exc:
  error={"type":type(exc).__name__,"message":str(exc)};traceback.print_exc()
 result={"schema":"hepta.b49-savedlambda-outer-result.v1","scientific_key":KEY,
 "diagnostic_completed":complete,"input_pins_unchanged":input_ok,
 "status":"PRESET_OUTER_TRANSFERS_RECORDED" if complete else "FAILED_WITHOUT_RETRY",
 "counts":COUNTS,"answer":answer,"error":error,"Python_denial_attempts":DENIALS,
 "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
 "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 "actual_FP_exclusion_admitted":False,"NumPy_Actor_exclusion_admitted":False,
 "NDU_OOS_or_deployment_qualification":False,"automatic_retry":False,
 "past_exposure_status":"all original protection data historically exposed"}
 save(out/"RESULT.json",result)
 print(json.dumps({"diagnostic_completed":complete,"status":result["status"],"error":error},sort_keys=True),flush=True)
 return 0 if complete else 2
if __name__=="__main__":sys.exit(main())
