"""One fixed exact state-error capacity diagnostic; never executes models or optimizers."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,stat,sys,time,traceback
sys.dont_write_bytecode=True
KEY="wsp601614-b49-state-capacity-20261220-v1"
OUTERKEY="wsp601614-b49-savedlambda-outer-20261220-v1"
CPU0=time.process_time();WALL0=time.monotonic()
COUNTS=dict(original_state_rows_read=0,saved_term_rows_read=0,epsilon_identity_checks=0,
stored_L1_from_reserve_recoveries=0,coupled_endpoint_evaluations=0,
capacity_maxima_completed=0,ranked_domain_views_completed=0,threshold_views_completed=0,
original_dual_recomputations=0,original_multiplier_words_decoded=0,
H_decode_or_dot_products=0,new_log_exp_or_sqrt=0,solver_calls=0,
model_Actor_DP_training_calls=0,new_candidates=0)
DATA_ROLES={"INNER_ROWS","SAVED_TERMS","OUTER_RESULT","OUTER_ENVELOPE","OUTER_PROTOCOL",
"OUTER_WORKER","EVIDENCE","ROOT_SCALAR_REVIEW","ROOT_BOX_REVIEW"}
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
 path=Path(item["path"]);need(path.name==name,"pinned input leaf");info=path.lstat()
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

def read_evidence(raw,p):
 bundle=json.loads(raw);need(bundle["schema"]=="hepta.b49-savedlambda-outer-evidence.v1","original evidence")
 need(set(bundle["objects"])==set(p["evidence_pins"]),"all original evidence roles")
 blobs={}
 for role,item in bundle["objects"].items():
  need(item["encoding"]=="utf8" and isinstance(item["body"],str),"UTF8 original")
  b=item["body"].encode();spec=p["evidence_pins"][role]
  need(len(b)==item["bytes"]==spec["bytes"]<=131072 and sha(b)==item["sha256"]==spec["sha256"],"evidence pin "+role)
  blobs[role]=b
 return blobs
def affine(a,b):return {"a":enc(a),"b":enc(b),"meaning":"a+b*K"}
def endpoint_value(ell,u,z,ll,lu,K,native):
 a=F(0);b=F(0)
 lo=ell-z;hi=z-u
 if lo>K:a+=ll*lo;b-=ll
 if hi>K:a+=lu*hi;b-=lu
 if not native:b=F(0)
 value=a+b*K;need(value>=0,"nonnegative capacity endpoint")
 COUNTS["coupled_endpoint_evaluations"]+=1
 return a,b,value
def write_line(stream,item):
 raw=(json.dumps(clean(item),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 append_file(stream,raw,4096)
def completed_output_pin(out,name):
 b=(out/name).read_bytes()
 return {"path":name,"bytes":len(b),"sha256":sha(b)}

def calculate(data,p,out):
 budget()
 outer=json.loads(data["OUTER_RESULT"]);env=json.loads(data["OUTER_ENVELOPE"])
 op=json.loads(data["OUTER_PROTOCOL"]);scalar=json.loads(data["ROOT_SCALAR_REVIEW"])
 box=json.loads(data["ROOT_BOX_REVIEW"]);blobs=read_evidence(data["EVIDENCE"],p)
 summary=json.loads(blobs["INNER_SUMMARY"]);first=json.loads(blobs["FIRST_PREFIX_RESULT"])
 selection=json.loads(blobs["SELECTION"]);old=json.loads(blobs["CONTINUATION_PROTOCOL"])
 need(outer["schema"]=="hepta.b49-savedlambda-outer-result.v1" and outer["scientific_key"]==OUTERKEY,"original outer identity")
 need(outer["diagnostic_completed"] is True and outer["input_pins_unchanged"] is True
 and env["diagnostic_completed"] is True and env["child_exit_code"]==0
 and env["child_stopped"] is True and env["timed_out"] is False,"completed original diagnostic")
 need(env["scientific_key"]==op["scientific_key"]==OUTERKEY,"outer envelope/protocol")
 need(op["worker"]["sha256"]==sha(data["OUTER_WORKER"])
 and op["worker"]["bytes"]==len(data["OUTER_WORKER"]),"original executed source")
 for role in ("INNER_ROWS","EVIDENCE"):
  spec=op["inputs"][role]
  need(spec["bytes"]==len(data[role]) and spec["sha256"]==sha(data[role]),"same outer input "+role)
 original_outputs={(v["bytes"],v["sha256"]) for v in env["outputs"]}
 for role in ("OUTER_RESULT","SAVED_TERMS"):
  need((len(data[role]),sha(data[role])) in original_outputs,"retained output "+role)
 need(scalar["passed"] is True and scalar["result_sha256"]==sha(data["OUTER_RESULT"])
 and scalar["exact_clip_and_inverse_domain_conditions"] is True,"root original scalar review")
 need(box["schema"]=="wsp-root-saved-scalars-eta-box-without-radius-v1"
 and box["status"]=="EXACT_SAVED_SCALAR_COMPARISONS_PASSED"
 and box["baseline_B49_squared_lt_one_from_nonnegative_Q"] is True,"root no-radius proof")
 need(box["all_eta_box_points_twice_f_strictly_below"]=={"numerator":"81","denominator":"4"}
 and box["dimension"]==49 and box["eta"]=={"numerator":"1","denominator":"2"},"fixed whole-box f bound")
 need(first["counts"]["exact_baseline_logit_dot_products"]==2271
 and first["counts"]["exact_storage_error_rows_checked"]==2271,"retained prefix reserve qualification")
 need(summary["dyadic_scale_exponent"]==80 and len(summary["epsilon49"])==49,"original dyadic rows")
 for eps in summary["epsilon49"]:
  need(eps=={"numerator":"1","denominator":"33554432"},"all stored epsilon = 2^-25")
  COUNTS["epsilon_identity_checks"]+=1
 need(old["files"]["INNER_ROWS"]["sha256"]==sha(data["INNER_ROWS"]),"original row production binding")
 need(old["files"]["INNER_SUMMARY"]["sha256"]==sha(blobs["INNER_SUMMARY"])
 and old["files"]["SELECTION"]["sha256"]==sha(blobs["SELECTION"]),"prefix summary and identities")
 ans=outer["answer"];need(ans["all_exact_reference_logits_inside_clip"] is True
 and ans["native_uniform_inverse_domain_valid"] is True,"qualified necessary inclusions")
 mu=rat(ans["logit_MU"]);width=rat(ans["endpoint_width_ceiling"]);eta=rat(ans["original_eta"])
 need(mu==F(1,65536) and width==F(1,1<<64) and eta==F(1,2),"fixed C/N shifts and eta")
 K=rat(ans["native_inverse_logit_relaxation_K"]);need(K>0,"positive saved native relaxation")
 radius=rat(ans["reused_available_B49_radius_squared"]);need(radius>0,"original radius")
 names={"C":"C_zero_margin_first_legal_necessary_outer",
 "N":"N_specified_native_B49_fixed_savedQ_necessary_outer"}
 original_domains={v["name"]:v for v in ans["domains"]}
 box_domains={v["name"]:v for v in box["domains"]};domains={}
 for name,full in names.items():
  row=original_domains[full]
  need(row["computed"] is True and row["stated_target_necessary_inclusion_established"] is True,"necessary outer "+name)
  g=rat(row["dual_lower_bound"]);need(row["dual_lower_bound"]==box_domains[full]["dual_lower_bound"],"same root saved g")
  need(rat(row["common_extra"])==width+mu+(K if name=="N" else 0),"same RHS shift")
  domains[name]={"name":full,"g":g,"K":K if name=="N" else F(0),
   "thresholds":{"original_R4":g-radius/2,"whole_eta_box_no_R4":g-F(81,8)}}
 positions=selection["selected_positions"]
 need(len(positions)==2271 and positions==sorted(set(positions))
 and all(isinstance(s,int) and 0<=s<2288 for s in positions),"original complete identity order")
 rows=data["INNER_ROWS"].splitlines();terms=data["SAVED_TERMS"].splitlines()
 need(len(rows)==len(terms)==2271,"all rows/terms")

 items={"C":[],"N":[]};positive_positions=[];zero_positions=[]
 with (out/"ALL_STATE_CAPACITIES.jsonl").open("xb") as stream:
  for index,(rb,tb) in enumerate(zip(rows,terms)):
   if index%16==0:budget()
   row=json.loads(rb);term=json.loads(tb);s=positions[index]
   need(row["s"]==term["state_position"]==s
   and term["constraint_rows"]==[2*index,2*index+1],"full row mapping")
   COUNTS["original_state_rows_read"]+=1;COUNTS["saved_term_rows_read"]+=1
   reserve=rat(row["RN32_reserve"])
   need(reserve>=0 and reserve==rat(term["reserve"]),"same qualified reserve")
   ll=rat(term["lambda_lower"]);lu=rat(term["lambda_upper"])
   need(ll>=0 and lu>=0,"original nonnegative state multipliers")
   positive=(ll>0 or lu>0)
   (positive_positions if positive else zero_positions).append(s)
   l1=reserve*(1<<25);COUNTS["stored_L1_from_reserve_recoveries"]+=1
   need(1<=l1<=49,"qualified augmented H L1 range")
   z0=rat(row["z0"]);span=eta*l1
   need(isinstance(row["L80"],str) and isinstance(row["U80"],str)
   and len(row["L80"])<=256 and len(row["U80"])<=256,"bounded saved dyadic cuts")
   ell=F(int(row["L80"]),1<<80)-width-mu
   upper=F(int(row["U80"]),1<<80)+width+mu
   need(ell<=upper,"old nonempty outward interval")
   saved={"state_position":s,"positive_multiplier_support":positive}
   for name in ("C","N"):
    shift=domains[name]["K"]
    left=endpoint_value(ell,upper,z0-span,ll,lu,shift,name=="N")
    right=endpoint_value(ell,upper,z0+span,ll,lu,shift,name=="N")
    side=1 if right[2]>left[2] else -1
    a,b,value=right if side==1 else left
    if not positive:need(value==0 and a==0 and b==0,"zero-support capacity")
    if positive:items[name].append((s,a,b,value,side))
    saved[name]={"endpoint":side,"capacity":affine(a,b)}
    COUNTS["capacity_maxima_completed"]+=1
   write_line(stream,saved)
  stream.flush();os.fsync(stream.fileno())
 need(COUNTS["coupled_endpoint_evaluations"]==9084
 and COUNTS["capacity_maxima_completed"]==4542,"fixed finite capacity count")
 reports={};inconsistent=False
 for name in ("C","N"):
  budget()
  ordered=sorted(items[name],key=lambda x:(-x[3],x[0]))
  need(len(ordered)==len(positive_positions),"all positive support retained")
  thresholds=domains[name]["thresholds"];cross={}
  for label,delta in thresholds.items():
   if delta<=0:cross[label]={"k_min":0,"reason":"nonpositive dual deficit","Delta":delta}
  acc_a=F(0);acc_b=F(0);acc=F(0)
  filename=name+"_RANKED_PREFIXES.jsonl"
  with (out/filename).open("xb") as stream:
   for rank,(s,a,b,value,side) in enumerate(ordered,1):
    if rank%16==0:budget()
    before=acc;before_a=acc_a;before_b=acc_b
    acc_a+=a;acc_b+=b;acc+=value
    write_line(stream,{"rank":rank,"state_position":s,"prefix":affine(acc_a,acc_b)})
    for label,delta in thresholds.items():
     if label not in cross and acc>=delta:
      need(before<delta,"first exact crossing")
      cross[label]={"k_min":rank,"Delta":delta,"crossing_state_position":s,
       "previous_prefix":affine(before_a,before_b),"crossing_prefix":affine(acc_a,acc_b),
       "previous_value":before,"crossing_value":acc,
       "strict_previous_below":True,"crossing_ge":True,"crossing_equal":acc==delta}
   stream.flush();os.fsync(stream.fileno())
  for label,delta in thresholds.items():
   if label not in cross:
    inconsistent=True
    cross[label]={"k_min":None,"Delta":delta,"total_capacity":acc,
     "reason":"total capacity below dual deficit; binding/nonempty-domain inconsistency, never report n+1"}
   COUNTS["threshold_views_completed"]+=1
  need(acc==acc_a+acc_b*domains[name]["K"],"affine prefix identity")
  reports[name]={"name":domains[name]["name"],"reused_dual_g":domains[name]["g"],
   "capacity_K":domains[name]["K"],"positive_support_count":len(ordered),
   "total_capacity":acc,"threshold_views":cross,"ranked_prefix_file":completed_output_pin(out,filename)}
  COUNTS["ranked_domain_views_completed"]+=1
 budget()
 return {"original_state_count":2271,"positive_support_positions":positive_positions,
 "zero_support_positions":zero_positions,"all_zero_support_states_remain_in_denominator":True,
 "capacity_encoding":"exact a+b*K; domain C uses K=0, domain N uses saved native K",
 "saved_native_K":K,"reused_available_B49_radius_squared":radius,
 "whole_box_f_upper_bound":F(81,8),"epsilon49_all_same":F(1,1<<25),
 "all_state_capacity_file":completed_output_pin(out,"ALL_STATE_CAPACITIES.jsonl"),
 "domains":reports,"binding_or_nonempty_domain_inconsistency":inconsistent,
 "cardinality_bound_admitted":not inconsistent,"attainability_or_unique_error_set_claimed":False}

def main():
 need(len(sys.argv)==5,"protocol, protocol SHA, declared root, output root")
 proto=Path(sys.argv[1]).resolve();root=Path(sys.argv[3]).resolve();out=Path(sys.argv[4]).resolve()
 raw=proto.read_bytes();need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen protocol identity")
 p=json.loads(raw)
 need(p["schema"]=="hepta.b49-state-capacity-protocol.v1" and p["scientific_key"]==KEY,"new fixed diagnostic")
 need(set(p["inputs"])==DATA_ROLES and root==Path(p["data_root"])
 and out.is_dir() and not out.is_symlink(),"fixed input roles/output")
 source=Path(__file__).read_bytes()
 need(len(source)==p["worker"]["bytes"] and sha(source)==p["worker"]["sha256"],"worker identity")
 observed=limits();install_guard(out)
 complete=False;error=None;answer=None;input_ok=False
 try:
  save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"limits":observed,
   "data_pins":p["inputs"],"maximum_diagnostics":1,"solver_or_model_calls":0,"automatic_retry":False})
  data={role:pinned(root,item) for role,item in p["inputs"].items()}
  need(sum(map(len,data.values()))==p["input_data_total_bytes"]<=4194304,"small complete input set")
  answer=calculate(data,p,out)
  for role,item in p["inputs"].items():need(pinned(root,item)==data[role],"inputs unchanged "+role)
  need(proto.read_bytes()==raw,"protocol unchanged")
  input_ok=True;complete=True
 except BaseException as exc:
  error={"type":type(exc).__name__,"message":str(exc)};traceback.print_exc()
 result={"schema":"hepta.b49-state-capacity-result.v1","scientific_key":KEY,
 "diagnostic_completed":complete,"input_pins_unchanged":input_ok,
 "status":"FIXED_STATE_CAPACITIES_RECORDED" if complete else "FAILED_WITHOUT_RETRY",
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
