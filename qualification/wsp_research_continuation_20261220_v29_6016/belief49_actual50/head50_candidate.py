"""One frozen B49 candidate, SAME50 actual saved-H heads; no search or body call."""
import ctypes,errno,hashlib,json,math,os,platform,resource,struct,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-belief49-head50-colab-20261220-v1"
CANDIDATE_SHA="b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb"
ROWS=(77,121,154,310,357,420,434,448,493,506,646,761,796,876,879,909,922,963,1003,1014,1033,1138,1141,1190,1192,1240,1262,1384,1401,1560,1637,1652,1747,2067,2080,2103,2117,2131,2138,2189,2191,2192,2197,2203,2219,2222,2246,2263,2275,2277)
THREADS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
ROLES={"CANDIDATE","BP4","R","H50","HEAD_ROWS","Q6","HEAD_RESULT","B49_RESULT","B49_PROTOCOL","OLD_PROFILE","ACTOR_SOURCE"}
COUNTS={x:0 for x in ("candidate_checkpoints_read","exact_full196_radius_checks","F32_to_F64_storage_words_verified","original_score_words_verified",
"row_heads_started","row_heads_completed","clip_started","clip_completed","exp_started","exp_completed",
"sigmoid_started","sigmoid_completed","terminal_expressions_started","terminal_expressions_completed",
"argmax_rows_started","argmax_rows_completed","argmax_comparisons","target_comparisons_started","target_comparisons_completed",
"non_B_score_words_compared","row_records_completed","new_H","new_tanh","new_represent","new_full_Actor",
"new_baseline_head","new_LP","new_optimizer","new_backward","new_DP","new_world","new_labels","new_candidate")}
PHASE="startup"
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def budget(phase):
 global PHASE
 PHASE=phase
 need(time.process_time()-CPU0<=39 and time.monotonic()-WALL0<=49,"internal finite budget "+phase)
class Outputs:
 def __init__(self):self.root=Path.cwd().resolve();self.handles={};self.sizes={};self.total=0
 def append(self,name,b):
  need(Path(name).name==name and not name.startswith("."),"output leaf")
  need(self.sizes.get(name,0)+len(b)<=4194304 and self.total+len(b)<=8388608,"original output cap")
  if name not in self.handles:self.handles[name]=(self.root/name).open("xb");self.sizes[name]=0
  f=self.handles[name];f.write(b);f.flush();os.fsync(f.fileno());self.sizes[name]+=len(b);self.total+=len(b)
 def once(self,name,v):need(name not in self.handles,"create-only output");self.append(name,enc(v))
 def progress(self,event,pos=None):
  self.append("PROGRESS.jsonl",enc({"event":event,"state_position":pos,"counts":dict(COUNTS),
  "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0}))
 def pins(self):
  ans=[]
  for name,size in sorted(self.sizes.items()):
   self.handles[name].flush();os.fsync(self.handles[name].fileno());b=(self.root/name).read_bytes()
   need(len(b)==size,"output stable");ans.append({"path":name,"bytes":size,"sha256":sha(b)})
  return ans
 def close(self):
  for f in self.handles.values():f.close()
def pin(root,item):
 name=item["name"];need(Path(name).name==name and name not in (".",".."),"input leaf")
 p=root/name;need(p.is_file() and not p.is_symlink() and p.stat().st_size==item["bytes"]<=4194304,"regular bounded input")
 b=p.read_bytes();need(len(b)==item["bytes"] and sha(b)==item["sha256"],"input identity "+name);return b
def all_inputs(p,root):
 need(set(p["files"])==ROLES,"eleven fixed data roles")
 need(p["scientific_key"]==KEY and p["schema"]=="hepta.belief49-candidate-actual50.v1","protocol identity")
 need(p["frozen_state_positions"]==list(ROWS) and p["candidate_sha256"]==CANDIDATE_SHA,"fixed candidate and50")
 need(p["maximum_candidate_head_calls"]==50 and p["maximum_actual_sigmoid_calls"]==50 and
 p["maximum_new_LP_calls"]==0 and p["maximum_new_candidates"]==0 and p["target_comparisons"]==190 and
 p["required_exact_F32_to_F64_storage_words"]==196,"finite counts")
 need(p["automatic_retry"] is False and p["original_radius_squared"]=={"numerator":"16","denominator":"1"},"frozen radius")
 names={x["name"] for x in p["files"].values()}|{p[x]["name"] for x in ("worker","numeric_helper","profile_helper","method")}|{"PROTOCOL_FROZEN.json"}
 need(len(names)==16 and {x.name for x in root.iterdir()}==names,"exact16 input/source members")
 d={k:pin(root,v) for k,v in p["files"].items()}
 need(sum(map(len,d.values()))==p["data_input_bytes"]<=1048576,"complete bounded data")
 for key in ("worker","numeric_helper","profile_helper","method"):pin(root,p[key])
 return d
def limits():
 expected={resource.RLIMIT_CPU:(45,46),resource.RLIMIT_AS:(1073741824,1073741824),
 resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in expected.items()),"unchanged scientific process limits")
 need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"single affinity/nice15")
 need(platform.system()=="Linux" and platform.machine()=="x86_64" and sys.byteorder=="little","declared numerical ABI")
 return {"rlimits":{str(k):list(resource.getrlimit(k)) for k in expected},"affinity":sorted(os.sched_getaffinity(0)),"nice":15}
def runtime_denials_and_inventory():
 need("numpy" not in sys.modules,"no early numerical import")
 import threadpoolctl
 module=Path(threadpoolctl.__file__).resolve();raw=module.read_bytes()
 cls=threadpoolctl.ThreadpoolController
 need(cls._system_libraries.get("libc") is None,"fresh actual inventory cache")
 libc=ctypes.CDLL("libc.so.6",mode=os.RTLD_NOLOAD)
 need(hasattr(libc,"dl_iterate_phdr"),"loaded libc inventory")
 cls._system_libraries["libc"]=libc
 need(cls._get_libc() is libc and "numpy" not in sys.modules,"actual loaded libc only; original inspection preserved")
 lib=ctypes.CDLL("libseccomp.so.2")
 lib.seccomp_init.argtypes=[ctypes.c_uint32];lib.seccomp_init.restype=ctypes.c_void_p
 lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
 lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint];lib.seccomp_rule_add.restype=ctypes.c_int
 lib.seccomp_load.argtypes=[ctypes.c_void_p];lib.seccomp_load.restype=ctypes.c_int
 lib.seccomp_release.argtypes=[ctypes.c_void_p];lib.seccomp_release.restype=None
 c=ctypes.CDLL(None,use_errno=True);c.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];c.prctl.restype=ctypes.c_int
 need(c.prctl(38,1,0,0,0)==0,"no_new_privs")
 denied=("fork","vfork","clone","clone3","execve","execveat","socket","socketpair","connect","bind","listen",
 "accept","accept4","sendto","sendmsg","sendmmsg","recvfrom","recvmsg","recvmmsg","shutdown","io_uring_setup","io_uring_enter","io_uring_register")
 ctx=lib.seccomp_init(0x7fff0000);need(bool(ctx),"seccomp context");native=[]
 try:
  for name in denied:
   nr=lib.seccomp_syscall_resolve_name(name.encode());need(nr>=0,"known syscall "+name)
   need(lib.seccomp_rule_add(ctx,0x00050000|errno.EPERM,nr,0)==0,"native process/network deny "+name);native.append({"name":name,"number":nr})
  need(lib.seccomp_load(ctx)==0,"native deny filter loaded")
 finally:lib.seccomp_release(ctx)
 need(c.prctl(39,0,0,0,0)==1 and c.prctl(21,0,0,0,0)==2,"actual NNP and seccomp mode")
 attempts=[]
 def audit(event,args):
  if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork","os.forkpty","os.posix_spawn","os.exec","pty.spawn"):
   attempts.append(event);raise PermissionError("additional process/network not allowed")
  if event=="import" and args:
   top=str(args[0]).split(".",1)[0]
   if top.startswith("hepta_") or top in {"colab_cli","google","googleapiclient","kaggle","boto3","botocore","azure","requests","httpx","scipy"}:
    attempts.append("SDK/solver import:"+top);raise PermissionError("SDK or solver not allowed")
 sys.addaudithook(audit)
 need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual thread before numerical import")
 return {"threadpoolctl_module":{"path":str(module),"bytes":len(raw),"sha256":sha(raw)},
 "loaded_libc_cache_only":True,"threadpool_info_and_native_num_threads_functions_unchanged":True,
 "native_process_thread_network_denials":native,"no_new_privs":1,"seccomp_mode":2},attempts
def decode_metadata(d,p,num):
 F=num["F"];tensors=num["tensors"];clean=num["clean"]
 b49=json.loads(d["B49_RESULT"]);bp=json.loads(d["B49_PROTOCOL"]);head=json.loads(d["HEAD_RESULT"])
 need(b49["scientific_completed"] is True and b49["exit_code"]==0 and b49["input_sources_unchanged"] is True and
 b49["scientific_key"]==bp["scientific_key"]=="wsp601614-belief49-colab-20261220-v1","actual completed candidate origin")
 need(b49["counts"]["LP_calls_started"]==b49["counts"]["LP_calls_returned"]==1 and
 b49["counts"]["F32_candidate_checkpoints_created"]==1 and b49["counts"]["actual_model_H_head_sigmoid_log_training_DP_calls"]==0,"original unique LP and zero head")
 post=b49["candidate_posterior"];need(post["ideal_same50_original_R4_feasibility_verified"] is True and
 post["all50_post_round_exact_inner_intervals_passed"] is True and post["non_B_checkpoint_bytes_unchanged"] is True,"stored ideal candidate qualification")
 need(sha(d["CANDIDATE"])==post["candidate"]["sha256"]==CANDIDATE_SHA and
 len(d["CANDIDATE"])==post["candidate"]["bytes"]==17592,"only actual stored candidate");COUNTS["candidate_checkpoints_read"]+=1
 for role in ("BP4","R","H50","HEAD_ROWS","Q6","HEAD_RESULT"):
  x=bp["files"][role];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"exact old scientific input "+role)
 need(bp["frozen_state_positions"]==list(ROWS) and bp["radius_squared"]==p["original_radius_squared"],"same50 original domain")
 need(head["qualified_only_as_this_finite_saved_H_head_readback"] is True and head["exit_code"]==0 and
 head["inputs_unchanged_after_run"] is True and head["completed_state_positions"]==list(ROWS),"old actual complete50")
 op={x["path"]:x for x in head["outputs"]}
 for role,name in (("Q6","ACTUAL_SCORES_Q6.f64le"),("HEAD_ROWS","ROW_READBACKS.jsonl"),("OLD_PROFILE","CURRENT_HEAD_PROFILE_BEFORE.json")):
  x=op[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"original output/profile binding")
 candidate,cwords=tensors(d["CANDIDATE"]);baseline,bwords=tensors(d["BP4"]);reference,rwords=tensors(d["R"])
 need(d["CANDIDATE"][:17384]==d["BP4"][:17384] and d["CANDIDATE"][17576:17588]==d["BP4"][17576:17588],"all non-B bytes unchanged")
 need(candidate[:3]==baseline[:3] and all(cwords[x]==bwords[x]==rwords[x] for x in ("network.w1","network.b1")),"Q147 and body original")
 norm=sum(((a-b)**2 for ar,br in zip(candidate,reference) for a,b in zip(ar,br)),F(0));COUNTS["exact_full196_radius_checks"]+=1
 need(norm<=16 and clean(norm)==post["full196_L2_to_original_R_squared"],"original full196 R4 exact finite-candidate gate")
 rows=[json.loads(x) for x in d["HEAD_ROWS"].splitlines()];need(len(rows)==50 and len(d["H50"])==19200 and len(d["Q6"])==2400,"all50 raw input sizes")
 comparisons=0
 for k,r in enumerate(rows):
  need(r["state_position"]==ROWS[k],"fixed50 order");h=d["H50"][384*k:384*(k+1)];q=d["Q6"][48*k:48*(k+1)]
  need(sha(h)==r["saved_H_row_sha256"],"unchanged saved H row")
  need([q[j:j+8].hex() for j in range(0,48,8)]==r["q6_f64le_hex"],"old actual six words")
  COUNTS["original_score_words_verified"]+=6
  legal=r["legal_actions"];target=r["existing_requested_label"]
  need(legal==sorted(set(legal)) and all(type(a) is int and 0<=a<6 for a in legal) and target in legal,"exact original legal targets")
  need(r["matches_existing_requested_label"] is (r["observed_lower_index_tie_action"]==target),"stored baseline action metadata")
  comparisons+=len(legal)-1
 need(comparisons==190,"exact candidate target comparison budget")
 need(sum(r["matches_existing_requested_label"] for r in rows)==head["completed_rows_matching_existing_requested_label"]==46,"retained baseline summary")
 return rows,cwords,{"non_B_checkpoint_bytes_unchanged":True,"Q147_words_unchanged":True,
 "full196_L2_to_original_R_squared":clean(norm),"original_R4_norm_gate_passed":True,
 "candidate_sha256":CANDIDATE_SHA,"old_ideal_posterior_recomputed":False,"original50_baseline_heads_recomputed":False,
 "original_baseline_target_matches":46,"planned_target_comparisons":190}
def exact_f32_lift_bytes(raw):
 need(len(raw)==4,"one original F32 storage word")
 word=int.from_bytes(raw,"little");sign=(word>>31)<<63;exponent=(word>>23)&255;fraction=word&0x7fffff
 need(exponent!=255,"finite original F32 word")
 if exponent:lift=sign|((exponent+896)<<52)|(fraction<<29)
 elif not fraction:lift=sign
 else:
  k=fraction.bit_length()-1
  lift=sign|((k-149+1023)<<52)|((fraction-(1<<k))<<(52-k))
 return lift.to_bytes(8,"little")
def layout(a):
 return {"shape":list(a.shape),"strides":list(a.strides),"dtype":str(a.dtype),
 "C_CONTIGUOUS":bool(a.flags.c_contiguous),"ALIGNED":bool(a.flags.aligned),"OWNDATA":bool(a.flags.owndata)}
def main():
 output=Outputs();p=None;root=None;raw=None;d=None;results=[];profile_before=None;profile_after=None
 limits_before=None;admission=None;gates=None;denials=[];error=None;code=2;inputs_unchanged=False;profile_stable=False
 try:
  budget("frozen protocol")
  need(len(sys.argv)==3 and len(sys.argv[2])==64,"protocol path and SHA")
  path=Path(sys.argv[1]).resolve();root=path.parent;raw=path.read_bytes()
  need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen head protocol identity")
  p=json.loads(raw);need(Path(__file__).resolve()==root/p["worker"]["name"],"pinned worker path")
  need(Path.cwd().name=="scientific" and not any(Path.cwd().iterdir()),"fresh output directory")
  limits_before=limits();d=all_inputs(p,root)
  output.once("INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"candidate_sha256":CANDIDATE_SHA,
  "frozen_state_positions":list(ROWS),"maximum_actual_candidate_heads":50,"maximum_actual_sigmoids":50,
  "maximum_new_LP_or_candidate_or_baseline_heads":0,"observed_limits":limits_before,"automatic_retry":False})
  for k in THREADS:need(os.environ.get(k)=="1","single-thread before numerical import")
  gates,denials=runtime_denials_and_inventory();output.once("RUNTIME_GATES.json",gates)
  num={"__name__":"_frozen_candidate_exact_io"}
  exec(compile(pin(root,p["numeric_helper"]),"pinned_exact_numeric","exec"),num)
  rows,words,admission=decode_metadata(d,p,num);output.once("CANDIDATE_INPUT_GATE.json",admission)
  budget("one NumPy import")
  need("numpy" not in sys.modules,"no early NumPy")
  import numpy as np
  helper={"__name__":"_frozen_actual_head_profile"}
  exec(compile(pin(root,p["profile_helper"]),"pinned_head_profile","exec"),helper)
  guard=helper["RoundingGuard"]();profile_before=helper["observe"](np,guard)
  output.once("CURRENT_HEAD_PROFILE_BEFORE.json",profile_before)
  old_profile=json.loads(d["OLD_PROFILE"]);output.once("PROFILE_COMPARISON_TO_STORED_BASELINE.json",
  {"same_complete_observed_profile":profile_before==old_profile,
  "different_top_level_fields":sorted(k for k in set(profile_before)|set(old_profile) if profile_before.get(k)!=old_profile.get(k)),
  "historical_platform_equivalence_claimed":False,"stored_baseline_profile_sha256":sha(d["OLD_PROFILE"]),
  "candidate_is_evaluated_only_on_this_observed_runtime":True})
  n={}
  for name,shape in (("w2",(4,48)),("b2",(4,))):
   b=words["network."+name];v=struct.unpack("<"+"f"*(len(b)//4),b)
   need(all(math.isfinite(x) for x in v),"finite F32 head words")
   n[name]=np.array(v,dtype=np.float64).reshape(shape).copy(order="C")
   need(n[name].flags.owndata and n[name].flags.c_contiguous and n[name].flags.aligned,"original owned C head layout")
   actual_array=n[name].tobytes(order="C")
   need(len(actual_array)==2*len(b),"exact promoted array extent")
   for i in range(len(b)//4):
    need(actual_array[8*i:8*(i+1)]==exact_f32_lift_bytes(b[4*i:4*(i+1)]),"actual F32 to F64 word including signed zero/subnormal")
    COUNTS["F32_to_F64_storage_words_verified"]+=1
  need(COUNTS["F32_to_F64_storage_words_verified"]==196,"all196 actual parameter promotions exact")
  output.once("HEAD_ARRAY_PROVENANCE.json",{"W2":layout(n["w2"]),"b2":layout(n["b2"]),
  "same_F32_to_F64_promotion_and_row_GEMV_as_original":True,"all196_actual_promoted_words_match_integer_lift":True,"candidate_sha256":CANDIDATE_SHA,"body_executed":False})
  for k,r in enumerate(rows):
   pos=ROWS[k];budget("candidate row "+str(pos));guard.check()
   raw_h=d["H50"][384*k:384*(k+1)];raw_old=d["Q6"][48*k:48*(k+1)]
   h=np.frombuffer(raw_h,dtype="<f8").copy(order="C")
   need(h.shape==(48,) and h.flags.owndata and h.flags.c_contiguous and h.flags.aligned and h.tobytes()==raw_h,"exact original H row")
   need(all(math.isfinite(float(x)) for x in h),"finite H")
   COUNTS["row_heads_started"]+=1;output.progress("before_candidate_four_output_row_head",pos)
   out = n["w2"] @ h+n["b2"]
   COUNTS["row_heads_completed"]+=1
   need(out.shape==(4,) and out.dtype==np.dtype("float64") and all(math.isfinite(float(x)) for x in out),"finite four-output head")
   out_raw=struct.pack("<4d",*out.tolist());output.append("ACTUAL_HEAD_OUT4.f64le",out_raw);guard.check()
   COUNTS["sigmoid_started"]+=1;COUNTS["clip_started"]+=1;output.progress("before_original_clip",pos)
   clipped=np.clip(out[3],-700,700)
   COUNTS["clip_completed"]+=1;COUNTS["exp_started"]+=1;output.progress("before_original_exp",pos)
   exponent=np.exp(-clipped)
   COUNTS["exp_completed"]+=1
   p_value=float(1/(1+exponent))
   COUNTS["sigmoid_completed"]+=1
   need(math.isfinite(p_value) and 0<=p_value<=1,"finite actual sigmoid")
   p_raw=struct.pack("<d",p_value);output.append("ACTUAL_BELIEF_P.f64le",p_raw);guard.check()
   COUNTS["terminal_expressions_started"]+=1;output.progress("before_original_minus_terminal",pos)
   minus=1-2*p_value
   COUNTS["terminal_expressions_completed"]+=1
   COUNTS["terminal_expressions_started"]+=1;output.progress("before_original_plus_terminal",pos)
   plus=2*p_value-1
   COUNTS["terminal_expressions_completed"]+=1
   q=[0.,*out[:3].tolist(),minus,plus];qraw=struct.pack("<6d",*q)
   need(all(math.isfinite(x) for x in q),"finite candidate scores");guard.check();output.append("ACTUAL_SCORES_Q6.f64le",qraw)
   legal=r["legal_actions"];target=r["existing_requested_label"]
   COUNTS["argmax_rows_started"]+=1;output.progress("before_original_legal_lower_index_argmax",pos)
   winner=legal[0]
   for a in legal[1:]:
    if q[a]>q[winner]:winner=a
    COUNTS["argmax_comparisons"]+=1
   COUNTS["argmax_rows_completed"]+=1
   comparisons=[]
   for a in legal:
    if a==target:continue
    COUNTS["target_comparisons_started"]+=1
    strict=a<target;passed=q[target]>q[a] if strict else q[target]>=q[a]
    comparisons.append({"competitor":a,"strict":strict,"passed":passed,
    "target_f64le_hex":qraw[8*target:8*(target+1)].hex(),"competitor_f64le_hex":qraw[8*a:8*(a+1)].hex()})
    COUNTS["target_comparisons_completed"]+=1
   same=[qraw[8*a:8*(a+1)]==raw_old[8*a:8*(a+1)] for a in range(4)]
   COUNTS["non_B_score_words_compared"]+=4
   record={"state_position":pos,"identity":r["identity"],"saved_H_row_sha256":sha(raw_h),
   "H_layout":layout(h),"out4_f64le_hex":[out_raw[i:i+8].hex() for i in range(0,32,8)],
   "p_f64le_hex":p_raw.hex(),"q6_f64le_hex":[qraw[i:i+8].hex() for i in range(0,48,8)],
   "stored_baseline_q6_f64le_hex":r["q6_f64le_hex"],"same_non_B_Q0_to_Q3_words":same,
   "legal_actions":legal,"target":target,"actual_lower_index_tie_action":winner,"matches_target":winner==target,
   "all_target_comparisons_passed":all(x["passed"] for x in comparisons),"comparisons":comparisons,
   "stored_baseline_action":r["observed_lower_index_tie_action"],"stored_baseline_matches_target":r["matches_existing_requested_label"],
   "terminal_numeric_antisymmetry":q[4]==-q[5],"terminal_bitwise_antisymmetry":qraw[32:40]==struct.pack("<d",-q[5])}
   need(record["matches_target"] is record["all_target_comparisons_passed"],"independent target comparison and argmax agree")
   output.append("ROW_READBACKS.jsonl",enc(record));results.append(record);COUNTS["row_records_completed"]+=1
   output.progress("candidate_row_completed",pos)
  budget("final profile and original pins")
  guard.check();profile_after=helper["observe"](np,guard);output.once("CURRENT_HEAD_PROFILE_AFTER.json",profile_after)
  profile_stable=profile_after==profile_before;need(profile_stable,"actual profile unchanged")
  need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual thread after50")
  all_inputs(p,root);need(path.read_bytes()==raw and limits()==limits_before,"all input/source/process pins unchanged")
  inputs_unchanged=True
  need(COUNTS["row_heads_completed"]==COUNTS["clip_completed"]==COUNTS["exp_completed"]==
  COUNTS["sigmoid_completed"]==COUNTS["argmax_rows_completed"]==COUNTS["row_records_completed"]==50 and
  COUNTS["terminal_expressions_completed"]==100 and COUNTS["target_comparisons_completed"]==COUNTS["argmax_comparisons"]==190,"complete finite workload")
  code=0
 except BaseException as exc:error={"phase":PHASE,"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
 complete=bool(code==0 and inputs_unchanged and profile_stable and len(results)==50)
 passed=bool(complete and all(x["matches_target"] and x["all_target_comparisons_passed"] for x in results))
 result={"schema":"hepta.belief49-candidate-actual50-result.v1","scientific_key":KEY,"candidate_sha256":CANDIDATE_SHA,
 "status":"ACTUAL_SAME50_CANDIDATE_ALL_TARGETS_PASSED" if passed else "ACTUAL_SAME50_CANDIDATE_HAS_FAILURES" if complete else "INCOMPLETE_PRESERVE_NO_RETRY",
 "scientific_completed":complete,"actual_same50_all_targets_passed":passed,"candidate_target_matches":sum(x["matches_target"] for x in results),
 "completed_state_positions":[x["state_position"] for x in results],"actual_target_failures":[x["state_position"] for x in results if not x["matches_target"]],
 "candidate_input_gate":admission,"input_source_pins_unchanged":inputs_unchanged,"observed_profile_stable":profile_stable,
 "non_B_Q0_to_Q3_words_different_from_retained_baseline":sum(not same for x in results for same in x["same_non_B_Q0_to_Q3_words"]),
 "same_profile_as_retained_baseline":None if profile_before is None or d is None else profile_before==json.loads(d["OLD_PROFILE"]),
 "stored_baseline_actual50_target_matches":46,"original_baseline_reexecuted":False,
 "causal_quality_gain_under_matched_platform_claimed":False,"all_candidate_FP_domain_claimed":False,
 "full2288_or_NDU_or_OOS_verified":False,"deployment_eligible":False,"automatic_retry":False,
 "subnormal_controls_or_global_candidate_error_bound_verified":False,"counts":dict(COUNTS),
 "outputs":output.pins(),"CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
 "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"actual_python_denial_attempts":denials,
 "observed_limits":limits_before,"error":error,"exit_code":code}
 output.once("RESULT.json",result);output.close()
 print(json.dumps({"scientific_completed":complete,"status":result["status"],"candidate_target_matches":result["candidate_target_matches"],
 "candidate_sha256":CANDIDATE_SHA,"counts":COUNTS,"error":error,"exit_code":code},sort_keys=True),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
