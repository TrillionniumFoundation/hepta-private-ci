"""One frozen50 actual row-head readback on saved current H; no body or solver."""
import hashlib,json,math,os,resource,struct,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-currenth-head50-colab-20261220-v1"
ROWS=(77,121,154,310,357,420,434,448,493,506,646,761,796,876,879,909,922,963,1003,1014,1033,1138,1141,1190,1192,1240,1262,1384,1401,1560,1637,1652,1747,2067,2080,2103,2117,2131,2138,2189,2191,2192,2197,2203,2219,2222,2246,2263,2275,2277)
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
COUNTS={k:0 for k in (
 "row_heads_started","row_heads_completed","sigmoid_started","sigmoid_completed",
 "terminal_rows_started","terminal_rows_completed","terminal_expressions_started","terminal_expressions_completed",
 "row_records_completed","saved_score_words_compared","actual_legal_action_readbacks",
 "numeric_terminal_antisymmetry_comparisons","bitwise_terminal_antisymmetry_comparisons",
 "aggregate_identity_rows_checked","aggregate_comparisons_checked",
 "new_first_layer_matvec","new_tanh","new_H","new_represent","new_Actor","new_DP","new_backward",
 "new_optimizer","new_world","new_label","new_weight_candidate","new_lambda_arithmetic",
 "new_necessary_RHS","new_certificate_replay","new_LP")}
PHASE="startup"
def sha(b):return hashlib.sha256(b).hexdigest()
def jsonbytes(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
def budget(phase):
 global PHASE
 PHASE=phase
 if time.process_time()-CPU0>39 or time.monotonic()-WALL0>49:raise RuntimeError("internal finite budget at "+phase)
def require(c,m):
 if not c:raise RuntimeError(m)
class Outputs:
 def __init__(self):
  self.root=Path.cwd().resolve();self.handles={};self.sizes={};self.total=0
 def append(self,name,b):
  require(Path(name).name==name and not name.startswith("."),"simple output name")
  require(self.sizes.get(name,0)+len(b)<=4*1024*1024,"per-file output cap")
  require(self.total+len(b)<=8*1024*1024,"total output cap")
  if name not in self.handles:self.handles[name]=(self.root/name).open("xb");self.sizes[name]=0
  h=self.handles[name];h.write(b);h.flush();os.fsync(h.fileno());self.sizes[name]+=len(b);self.total+=len(b)
 def once(self,name,v):require(name not in self.handles,"create-once output");self.append(name,jsonbytes(v))
 def progress(self,event,row=None):
  self.append("PROGRESS.jsonl",jsonbytes({"event":event,"state_position":row,"counts":dict(COUNTS),
   "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0}))
 def identities(self):
  for h in self.handles.values():h.flush();os.fsync(h.fileno())
  ans=[]
  for name,size in sorted(self.sizes.items()):
   b=(self.root/name).read_bytes();require(len(b)==size,"output length changed")
   ans.append({"path":name,"bytes":len(b),"sha256":sha(b)})
  return ans
 def close(self):
  for h in self.handles.values():h.close()
def checked_inputs(root,p):
 require(p["schema"]=="hepta.current-saved-H-head50-protocol.v1","protocol schema")
 require(p["scientific_key"]==KEY and p["frozen_state_positions"]==list(ROWS),"frozen50 key/rows")
 require(p["counts"]=={"states_total":2288,"hidden_width":48,"heads":50,"support_states":98,"support_comparisons":99,
  "head_outputs":200,"belief_values":50,"terminal_expressions":100,"score_words":300},"frozen counts")
 require(p["process_contract"]=={"CPU_soft_seconds":45,"CPU_hard_seconds":46,"wall_seconds":60,
  "address_space_bytes":1073741824,"file_size_bytes":4194304,"nofile":64,"affinity_count":1,"nice":15,
  "internal_CPU_guard_seconds":39,"internal_wall_guard_seconds":49},"frozen process contract")
 names=[x["name"] for x in p["files"]]
 require(len(names)==13 and len(set(names))==13,"13 pinned files plus protocol")
 require(set(names)=={"worker.py","head_numeric_profile.py","METHOD_FOR_REVIEW.md","BP4.safetensors",
  "CURRENT_H48.f64le","LP_BASELINE_Q6.f64le","MASKS.uint8","LABELS.uint8","ROW_IDENTITIES.json",
  "CURRENT_H_RESULT.json","CURRENT_H_PROFILE_REFERENCE.json","TERMINAL_COEFFICIENT_RESULT.json","joint_deploy.py"},"exact input files")
 require({x.name for x in root.iterdir()}==set(names)|{"PROTOCOL_FROZEN.json"},"exact private input directory")
 data={}
 for pin in p["files"]:
  require(Path(pin["name"]).name==pin["name"],"simple input name")
  f=root/pin["name"];require(f.is_file() and not f.is_symlink(),"regular input")
  require(f.stat().st_size==pin["bytes"]<=4*1024*1024,"input size")
  b=f.read_bytes();require(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"input identity "+pin["name"])
  data[pin["name"]]=b
 require(sum(map(len,data.values()))+len((root/"PROTOCOL_FROZEN.json").read_bytes())<=8*1024*1024,"total input cap")
 return data
def runtime_limits():
 observed={"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),"AS":list(resource.getrlimit(resource.RLIMIT_AS)),
  "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),"NOFILE":list(resource.getrlimit(resource.RLIMIT_NOFILE)),
  "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0)}
 require(observed["CPU"]==[45,46] and observed["AS"]==[1073741824,1073741824] and
  observed["FSIZE"]==[4194304,4194304] and observed["NOFILE"]==[64,64] and
  len(observed["affinity"])==1 and observed["nice"]==15,"ordinary v14 process limits")
 return observed
def layout(a):
 return {"shape":list(a.shape),"strides":list(a.strides),"dtype":str(a.dtype),
  "C_CONTIGUOUS":bool(a.flags.c_contiguous),"F_CONTIGUOUS":bool(a.flags.f_contiguous),
  "ALIGNED":bool(a.flags.aligned),"OWNDATA":bool(a.flags.owndata)}
def checkpoint_head(blob,np):
 require(len(blob)>=8,"checkpoint header")
 n=struct.unpack("<Q",blob[:8])[0];require(0<n<=65536 and 8+n<=len(blob),"checkpoint header bound")
 header=json.loads(blob[8:8+n]);data=blob[8+n:]
 shapes={"network.w1":[48,85],"network.b1":[48],"network.w2":[4,48],"network.b2":[4]}
 require(set(header)-{"__metadata__"}==set(shapes),"checkpoint tensor set")
 spans=[];pieces={}
 for name,shape in shapes.items():
  d=header[name];require(d["dtype"]=="F32" and d["shape"]==shape,"checkpoint tensor shape/dtype")
  a,b=d["data_offsets"];count=math.prod(shape)
  require(type(a) is int and type(b) is int and 0<=a<b<=len(data) and b-a==4*count,"checkpoint tensor extent")
  spans.append((a,b));pieces[name]=data[a:b]
 spans.sort();require(spans[0][0]==0 and spans[-1][1]==len(data) and
  all(spans[i][1]==spans[i+1][0] for i in range(len(spans)-1)),"complete nonoverlapping checkpoint")
 head={}
 for short,shape in (("w2",(4,48)),("b2",(4,))):
  raw=pieces["network."+short];vals=struct.unpack("<"+"f"*(len(raw)//4),raw)
  require(all(math.isfinite(x) for x in vals),"finite stored F32 output weights")
  arr=np.array(vals,dtype=np.float64).reshape(shape).copy(order="C")
  require(arr.flags.owndata and arr.flags.c_contiguous and arr.flags.aligned,"owned C head arrays")
  head[short]=arr
 provenance={"header":header,"unchanged_first_layer_raw_sha256":{k:sha(pieces[k]) for k in ("network.w1","network.b1")},
  "W2_layout":layout(head["w2"]),"b2_layout":layout(head["b2"]),
  "F32_to_F64_exact_conversion":True,"first_layer_arithmetic_performed":False}
 return head,provenance

def metadata_checks(data):
 rows=json.loads(data["ROW_IDENTITIES.json"])["rows"];require(len(rows)==2288,"full row identities")
 require(len(data["CURRENT_H48.f64le"])==2288*48*8 and len(data["LP_BASELINE_Q6.f64le"])==2288*6*8,"full saved tensor lengths")
 masks=data["MASKS.uint8"];labels=data["LABELS.uint8"]
 require(len(masks)==2288*6 and len(labels)==2288 and all(x in (0,1) for x in masks),"full action metadata")
 require(all(0<=labels[i]<6 and masks[6*i+labels[i]] for i in range(2288)),"existing requested labels legal")
 hresult=json.loads(data["CURRENT_H_RESULT.json"])
 require(hresult["counts"]["hidden_rows_completed"]==2288 and hresult["counts"]["new_head_forward"]==0,"current H provenance counts")
 require(any(x["path"]=="ACTUAL_H48.f64le" and x["bytes"]==len(data["CURRENT_H48.f64le"]) and
  x["sha256"]==sha(data["CURRENT_H48.f64le"]) for x in hresult["outputs"]),"current H provenance identity")
 oldprofile=json.loads(data["CURRENT_H_PROFILE_REFERENCE.json"])
 require(oldprofile["binary64_format_pass"] is True,"saved H profile provenance")
 agg=json.loads(data["TERMINAL_COEFFICIENT_RESULT.json"])
 require(agg["supported_comparisons"]==99 and agg["supported_states"]==98 and
  agg["comparisons_with_terminal"]==50 and agg["comparisons_without_terminal"]==49 and
  agg["states_with_nonzero_terminal_coefficient"]==50 and agg["lambda_reselected"] is False and
  agg["new_H_head_terminal_LP_weights"]==0 and agg["actual_terminal_antisymmetry_verified"] is False,"frozen existing aggregation")
 entries=agg["all_state_coefficients"];require(len(entries)==98,"all98 stored aggregation rows")
 positions=[];nonzero=[];comparisons=[]
 for a in entries:
  pos=a["state_position"];require(type(pos) is int and 0<=pos<2288,"stored position")
  ident=rows[pos];domain={0:"design161",1:"fresh128"}.get(a["domain"])
  require(domain==ident["domain"] and a["world_index"]==ident["world_index"] and a["local_state"]==ident["state"],"stored state mapping")
  require(isinstance(a["kappa"]["numerator"],str) and isinstance(a["kappa"]["denominator"],str) and int(a["kappa"]["denominator"])>0,"stored rational syntax")
  nonzero_flag=a["kappa"]["numerator"]!="0"
  require(a["terminal_cancels"] is (not nonzero_flag),"stored kappa flag")
  if nonzero_flag:nonzero.append(pos)
  for c in a["comparisons"]:
   require(c["state_position"]==pos and c["domain"]==a["domain"] and c["world_index"]==a["world_index"] and c["local_state"]==a["local_state"],"stored comparison identity")
   comparisons.append(c["comparison_index"]);COUNTS["aggregate_comparisons_checked"]+=1
  positions.append(pos);COUNTS["aggregate_identity_rows_checked"]+=1
 require(len(set(positions))==98 and len(comparisons)==99 and len(set(comparisons))==99,"frozen support uniqueness")
 require(tuple(nonzero)==ROWS,"exact existing nonzero-state list; no reselection")
 return rows,masks,labels,{"supported_states":98,"supported_comparisons":99,
  "frozen_nonzero_terminal_positions":list(ROWS),"lambda_reselected":False,"lambda_reaggregated":False,
  "previous_actual_terminal_antisymmetry_verified":False,"current_H_provenance_status":hresult["status"],
  "old_H_profile_reference_only":True}

def main():
 output=Outputs();root=None;p=None;protocol_sha=None;input_recheck=False;profile_stable=False
 rows_done=[];profile_before=None;profile_after=None;head_meta=None;limits=None;provenance=None;error=None;exit_code=2
 try:
  budget("frozen input verification")
  require(len(sys.argv)==2 and len(sys.argv[1])==64,"expected frozen protocol SHA argv")
  protocol_sha=sys.argv[1];root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
  require(root.is_dir() and output.root!=root,"ordinary separate input/output directories")
  proto_path=root/"PROTOCOL_FROZEN.json";raw_proto=proto_path.read_bytes()
  require(len(raw_proto)<=4*1024*1024 and sha(raw_proto)==protocol_sha,"frozen protocol identity")
  p=json.loads(raw_proto);data=checked_inputs(root,p)
  require(Path(__file__).resolve()==(root/"worker.py").resolve(),"execute the frozen private worker")
  require(sys.byteorder=="little","declared little-endian runtime")
  rows,masks,labels,provenance=metadata_checks(data)
  limits=runtime_limits()
  output.once("INTENT.json",{"schema":"hepta.current-saved-H-head50-intent.v1","scientific_key":KEY,
   "protocol_sha256":protocol_sha,"input_pins":p["files"],"frozen_state_positions":list(ROWS),
   "observed_process_limits":limits,"planned_counts":p["counts"],"automatic_retry":False,
   "no_H_or_body_recomputation":True,"new_lambda_or_certificate_arithmetic":False})
  budget("import existing numpy and profile")
  require("numpy" not in sys.modules,"thread environment must precede NumPy import")
  for k in THREAD_KEYS:os.environ[k]="1"
  import numpy as np
  import runpy
  helper=runpy.run_path(str(root/"head_numeric_profile.py"),run_name="_frozen_head50_profile")
  guard=helper["RoundingGuard"]();profile_before=helper["observe"](np,guard)
  output.once("CURRENT_HEAD_PROFILE_BEFORE.json",profile_before)
  require(profile_before["byteorder"]=="little" and len(profile_before["affinity"])==1,"current head platform")
  n,head_meta=checkpoint_head(data["BP4.safetensors"],np)
  output.once("HEAD_ARRAY_PROVENANCE.json",head_meta)
  for pos in ROWS:
   budget("head state "+str(pos))
   raw_h=data["CURRENT_H48.f64le"][pos*48*8:(pos+1)*48*8]
   h=np.frombuffer(raw_h,dtype="<f8").copy(order="C")
   require(h.shape==(48,) and h.dtype==np.dtype("float64") and h.flags.owndata and
    h.flags.c_contiguous and h.flags.aligned and h.tobytes(order="C")==raw_h,"exact owned saved H row")
   require(all(math.isfinite(float(x)) for x in h),"finite selected saved H")
   raw_old_q=data["LP_BASELINE_Q6.f64le"][pos*48:(pos+1)*48]
   old_q=struct.unpack("<6d",raw_old_q);require(all(math.isfinite(x) for x in old_q),"finite original saved Q")
   guard.check();COUNTS["row_heads_started"]+=1;output.progress("before_four_output_row_head",pos)
   out = n["w2"] @ h+n["b2"]
   COUNTS["row_heads_completed"]+=1
   require(out.shape==(4,) and out.dtype==np.dtype("float64"),"four binary64 head outputs")
   out_raw=struct.pack("<4d",*out.tolist());output.append("ACTUAL_HEAD_OUT4.f64le",out_raw)
   require(all(math.isfinite(float(x)) for x in out),"finite actual head");guard.check()
   budget("sigmoid state "+str(pos))
   COUNTS["sigmoid_started"]+=1;output.progress("before_original_scalar_sigmoid",pos)
   p_value = float(1/(1+np.exp(-np.clip(out[3],-700,700))))
   COUNTS["sigmoid_completed"]+=1
   p_raw=struct.pack("<d",p_value);output.append("ACTUAL_BELIEF_P.f64le",p_raw)
   require(math.isfinite(p_value) and 0<=p_value<=1,"finite actual belief in unit interval");guard.check()
   COUNTS["terminal_rows_started"]+=1;COUNTS["terminal_expressions_started"]+=2
   output.progress("before_two_original_terminal_expressions",pos)
   q = [0.,*out[:3].tolist(),1-2*p_value,2*p_value-1]
   COUNTS["terminal_rows_completed"]+=1;COUNTS["terminal_expressions_completed"]+=2
   q_raw=struct.pack("<6d",*q);output.append("ACTUAL_SCORES_Q6.f64le",q_raw)
   require(all(math.isfinite(x) for x in q),"finite actual six scores");guard.check()

   legal=[a for a in range(6) if masks[6*pos+a]]
   require(legal,"nonempty legal mask");winner=legal[0]
   for a in legal[1:]:
    if q[a]>q[winner]:winner=a
   COUNTS["actual_legal_action_readbacks"]+=1
   equal=[q_raw[8*a:8*(a+1)]==raw_old_q[8*a:8*(a+1)] for a in range(6)]
   COUNTS["saved_score_words_compared"]+=6
   numeric_anti=q[4]==-q[5];bitwise_anti=q_raw[32:40]==struct.pack("<d",-q[5])
   COUNTS["numeric_terminal_antisymmetry_comparisons"]+=1;COUNTS["bitwise_terminal_antisymmetry_comparisons"]+=1
   record={"state_position":pos,"identity":rows[pos],"saved_H_row_sha256":sha(raw_h),"H_row_layout":layout(h),
    "out4_f64le_hex":[out_raw[8*i:8*(i+1)].hex() for i in range(4)],"p_f64le_hex":p_raw.hex(),
    "q6_f64le_hex":[q_raw[8*i:8*(i+1)].hex() for i in range(6)],
    "original_q6_f64le_hex":[raw_old_q[8*i:8*(i+1)].hex() for i in range(6)],
    "same_original_score_words":equal,"legal_actions":legal,"observed_lower_index_tie_action":winner,
    "existing_requested_label":labels[pos],"matches_existing_requested_label":winner==labels[pos],
    "terminals_numerically_antisymmetric":numeric_anti,"terminals_bitwise_antisymmetric":bitwise_anti}
   output.append("ROW_READBACKS.jsonl",jsonbytes(record));rows_done.append(record)
   COUNTS["row_records_completed"]+=1;output.progress("row_evidence_completed",pos)
  budget("post-readback profile")
  guard.check();profile_after=helper["observe"](np,guard)
  output.once("CURRENT_HEAD_PROFILE_AFTER.json",profile_after)
  profile_stable=profile_before==profile_after
  require(profile_stable,"new current head profile changed; outputs preserved and unqualified")
  require(COUNTS["row_heads_started"]==COUNTS["row_heads_completed"]==50 and
   COUNTS["sigmoid_started"]==COUNTS["sigmoid_completed"]==50 and
   COUNTS["terminal_rows_started"]==COUNTS["terminal_rows_completed"]==50 and
   COUNTS["terminal_expressions_started"]==COUNTS["terminal_expressions_completed"]==100 and
   COUNTS["row_records_completed"]==50 and COUNTS["saved_score_words_compared"]==300 and
   COUNTS["actual_legal_action_readbacks"]==50,"frozen actual counts")
  require(output.sizes["ACTUAL_HEAD_OUT4.f64le"]==1600 and output.sizes["ACTUAL_BELIEF_P.f64le"]==400 and
   output.sizes["ACTUAL_SCORES_Q6.f64le"]==2400,"full raw output lengths")
  budget("post-input verification")
  checked_inputs(root,p);require(sha((root/"PROTOCOL_FROZEN.json").read_bytes())==protocol_sha,"protocol unchanged")
  input_recheck=True;exit_code=0
 except Exception as e:
  error={"phase":PHASE,"type":type(e).__name__,"message":str(e)[:4096]}
  traceback.print_exc()
 finally:
  if root is not None and p is not None and not input_recheck:
   try:
    checked_inputs(root,p);require(sha((root/"PROTOCOL_FROZEN.json").read_bytes())==protocol_sha,"protocol unchanged")
    input_recheck=True
   except Exception as e:
    if error is None:error={"phase":"final input verification","type":type(e).__name__,"message":str(e)[:4096]}
    exit_code=2
  status="CURRENT_SAVED_H_HEAD50_ACTUAL_READBACK_COMPLETE" if exit_code==0 else "PARTIAL_OR_UNQUALIFIED_HEAD_READBACK_DO_NOT_RETRY"
  observed_outputs=output.identities()
  result={"schema":"hepta.current-saved-H-head50-result.v1","scientific_key":KEY,"status":status,"exit_code":exit_code,
   "protocol_sha256":protocol_sha,"counts":COUNTS,"completed_state_positions":[x["state_position"] for x in rows_done],
   "inputs_unchanged_after_run":input_recheck,"current_head_profile_unchanged":profile_stable,
   "qualified_only_as_this_finite_saved_H_head_readback":exit_code==0,"runtime_equivalence_with_historical_platform":False,
   "body_or_full_Actor_executed":False,"full2288_actions_or_root_NDU_verified":False,
   "actual_FP_necessary_certificate_or_witness_transfer_claimed":False,"model_quality_improvement_claimed":False,
   "subnormal_control_or_candidate_dot_error_premises_verified":False,
   "automatic_retry":False,"new_weights_or_deployment":False,"provenance":provenance,
   "completed_rows_matching_existing_requested_label":sum(x["matches_existing_requested_label"] for x in rows_done),
   "completed_score_words_differing_from_original":sum(not v for x in rows_done for v in x["same_original_score_words"]),
   "all_completed_terminals_numerically_antisymmetric":all(x["terminals_numerically_antisymmetric"] for x in rows_done) if rows_done else None,
   "all_completed_terminals_bitwise_antisymmetric":all(x["terminals_bitwise_antisymmetric"] for x in rows_done) if rows_done else None,
   "observed_process_limits":limits,"error":error,"outputs":observed_outputs,
   "output_bytes_before_result":output.total,"CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
   "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
   "scope":"Only the frozen50 existing states, saved current H, unchanged BP4 output weights, and this observed current head profile."}
  output.once("RESULT.json",result);output.close()
  print(json.dumps({"status":status,"exit_code":exit_code,"counts":COUNTS,"CPU_seconds":result["CPU_seconds"],
   "wall_seconds":result["wall_seconds"]},sort_keys=True,allow_nan=False),flush=True)
 return exit_code
if __name__=="__main__":sys.exit(main())
