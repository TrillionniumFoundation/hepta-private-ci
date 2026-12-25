"""Frozen ACT40 cached-head comparison: scalar CE root versus 80-step PGD.
No encoder construction, backpropagation, new labels or production writes.
"""
from __future__ import annotations
import ast,hashlib,io,json,math,os,resource,stat,struct,sys,time,traceback,types
from fractions import Fraction
from pathlib import Path
os.environ.update(PYTHONDONTWRITEBYTECODE="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",
 USE_TF="0",TOKENIZERS_PARALLELISM="false",OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",
 OPENBLAS_NUM_THREADS="2",CUDA_VISIBLE_DEVICES="",HIP_VISIBLE_DEVICES="",ROCR_VISIBLE_DEVICES="")
sys.dont_write_bytecode=True
START=time.monotonic();OUT=None
PIN_EXPERIMENT="74f1ac4363f01e6634b331c0e08448bf7580bb35dd61b533c791ac0fa7bfa3b7"
PIN_CAPTURE="55e6d5ea1171c9c031168b3de2cff0781f02ec868af412c5946287759f27e5b5"
PIN_SCALAR="99e533d6f83ca7c0ad91fb56666433839149a997d78d80c86f0138412e54a895"
R={"schema":"wsp.r22.ACT40.scalar-comparison.v1","experiment_sha256":PIN_EXPERIMENT,
 "full_model_forwards":0,"encoder_forwards":0,"network_backpropagation_steps":0,
 "baseline_head_attempts":0,"baseline_head_completed":0,"feature_inner_linear_calls":0,
 "additional_base_linear_calls":0,
 "candidate_head_attempts":0,"candidate_head_completed":0,"production_writes":False,
 "new_holdout":False,"data_scope":"Original40 selected balanced training observations"}
H=lambda b:hashlib.sha256(b).hexdigest()
def read(path,pin,maximum):
 p=Path(path)
 if not p.is_absolute() or p.resolve()!=p:raise RuntimeError("PATH_IDENTITY")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
 try:
  a=os.fstat(fd)
  if not stat.S_ISREG(a.st_mode) or a.st_size>maximum or a.st_nlink!=1:raise RuntimeError("FILE_TYPE_SIZE")
  chunks=[]
  while True:
   z=os.read(fd,1048576)
   if not z:break
   chunks.append(z)
  raw=b"".join(chunks);b=os.fstat(fd);stamp=lambda z:(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
  if stamp(a)!=stamp(b) or stamp(b)!=stamp(p.lstat()) or H(raw)!=pin:raise RuntimeError("INPUT_PIN_CHANGED")
  return raw
 finally:os.close(fd)
def write(name,raw):
 if OUT is None or Path(name).name!=name:raise RuntimeError("OUTPUT_NAME")
 with (OUT/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 (OUT/name).chmod(0o600)
def clock():
 if time.monotonic()-START>100:raise RuntimeError("COOPERATIVE_TIME_LIMIT")
def integers(a):
 # Every finite F32 value is exactly an integer times 2^-149.
 for v in a.reshape(-1).view("uint32"):
  v=int(v);e=(v>>23)&255;m=v&0x7fffff
  if e==255:raise RuntimeError("NONFINITE_F32")
  z=m if e==0 else ((1<<23)|m)<<(e-1)
  yield -z if v>>31 else z
def exact_layer(candidate,parent):
 q=n=0
 for x,y in zip(integers(candidate),integers(parent)):
  q+=y*y;n+=(x-y)**2
 return {"q":q,"n":n,"within":40000*n<=q}
def summarize_norm(layers):
 n=sum(v["n"] for v in layers.values());q=sum(v["q"] for v in layers.values())
 return {"scale_squared":"2^-298","layers":{k:{"q":str(v["q"]),"n":str(v["n"]),
  "exact_layer_pass":v["within"],"relative_l2_display":math.sqrt(v["n"]/v["q"])} for k,v in layers.items()},
  "global_n":str(n),"global_q":str(q),"exact_global_pass":160000*n<=q,
  "all_layers_and_global_pass":all(v["within"] for v in layers.values()) and 160000*n<=q,
  "global_relative_l2_display":math.sqrt(n/q)}
def rat(f):return {"numerator":str(f.numerator),"denominator":str(f.denominator),"display_only":float(f)}
def main():
 global OUT
 c=json.loads(sys.stdin.read());pt=c["experiment_text"].encode();ct=c["capture_protocol_text"].encode()
 if H(pt)!=PIN_EXPERIMENT or H(ct)!=PIN_CAPTURE:raise RuntimeError("PROTOCOL_PIN")
 p=json.loads(pt);cp=json.loads(ct)
 code=sys.orig_argv[sys.orig_argv.index("-c")+1].encode()
 if H(code)!=c["source_sha256"]:raise RuntimeError("SOURCE_PIN")
 scalar_text=c["scalar_math_text"]
 if H(scalar_text.encode())!=PIN_SCALAR:raise RuntimeError("SCALAR_PIN")
 ns={};exec(compile(scalar_text,"<pinned-scalar-math>","exec"),ns)
 normraw=c["norm_reference_text"].encode()
 if H(normraw)!=cp["norm_reference_sha256"]:raise RuntimeError("NORM_REFERENCE_PIN")
 ref=json.loads(normraw)
 out=Path(c["output"])
 if not out.is_absolute() or out.parent.resolve()!=out.parent:raise RuntimeError("OUTPUT_PARENT")
 out.mkdir(mode=0o700,exist_ok=False);OUT=out
 write("EXPERIMENT_LOCK.json",pt);write("solve40.py",code);write("scalar_math.py",scalar_text.encode())
 available=next(int(x.split()[1])*1024 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
 R["memavailable_before_import"]=available
 if available<2*1024**3:raise RuntimeError("MEMAVAILABLE_2GIB")
 raw_receipt=read(c["capture_receipt"],c["capture_receipt_sha256"],262144);receipt=json.loads(raw_receipt)
 if (receipt.get("status")!="SUCCEEDED" or receipt.get("accepted_capture") is not True
  or receipt["protocol_sha256"]!=PIN_CAPTURE or receipt["experiment_sha256"]!=PIN_EXPERIMENT
  or receipt["source_sha256"]!=c["capture_source_sha256"] or receipt["attempted_model_forwards"]!=40
  or receipt["model_forward_count"]!=40 or receipt["accepted_rows"]!=40
  or receipt["selected_order_digest"]!=p["ordered_rows_digest"]
  or receipt["source_adapter_sha256"]!=p["source_sha256"]):raise RuntimeError("CAPTURE_ACCEPTANCE")
 raw_npz=read(c["capture_npz"],receipt["snapshot_sha256"],16*1048576)
 raw_source=read(c["source_adapter"],p["source_sha256"],65536)
 candidate=json.loads(read(c["original_candidate"],cp["pinned_input_sha256"]["candidate"],1048576))
 profile=candidate["action_training_profile"]
 if profile["profile_id"]!=cp["profile_id"] or profile["action_temperature_training_only"]!=p["temperature"]:raise RuntimeError("PROFILE")
 runtime=Path(c["runtime"])
 required={"model.py":cp["model_source_sha256"],"resident_model.py":cp["resident_model_source_sha256"],
  "resident_training_v2.py":"4fe1f0131d75fea5b566e5a38971d785d0e3dd1dd05d99ae594e83fe86b06085",
  "resident_action_v2_research.py":"57107c7d5ba3eb72dd20ca7985a454f7c70b9c57dcfe417454fa49396edd5674",
  "integrity.py":"85b038abf31b281a6972d48ac2ed96c2124353f47c17316dcdb10b331de01694"}
 sources={n:read(runtime/"learn/laya_cell"/n,pin,1048576).decode() for n,pin in required.items()}
 import numpy as np
 import torch
 from torch import nn
 from torch.nn import functional as F
 if torch.__version__!=p["resources"]["torch"] or np.__version__!=p["resources"]["numpy"]:raise RuntimeError("NUMERIC_VERSION")
 torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
 with np.load(io.BytesIO(raw_npz),allow_pickle=False) as z:arrays={k:np.array(z[k],copy=True) for k in z.files}
 if set(arrays)!=set(receipt["arrays"]):raise RuntimeError("ARRAY_SET")
 for k,v in arrays.items():
  pin=receipt["arrays"][k]
  if str(v.dtype)!=pin["dtype"] or list(v.shape)!=pin["shape"] or H(v.tobytes())!=pin["sha256"] or not np.isfinite(v).all():raise RuntimeError("ARRAY_PIN")
 hidden=arrays["act_final_input"];captured=arrays["act_logits"];base_logits=arrays["act_base_logits"]
 labels=arrays["parent_correct"]
 if hidden.shape!=(40,256) or hidden.dtype!=np.float32 or captured.shape!=(40,2) or base_logits.shape!=(40,2) or labels.shape!=(40,) or labels.dtype!=np.bool_ or int(labels.sum())!=20:raise RuntimeError("ACT_SHAPES")
 def same(a,b,label):
  if a.shape!=b.shape or a.dtype!=b.dtype or a.tobytes()!=b.tobytes():raise RuntimeError("EXACT_"+label)
 same(hidden,arrays["act_hidden"],"HIDDEN")
 hdrn=struct.unpack("<Q",raw_source[:8])[0];start=8+hdrn
 if not 2<=hdrn<=8192:raise RuntimeError("HEADER_SIZE")
 header=json.loads(raw_source[8:start]);names={k for k in header if k!="__metadata__"}
 expected={"model."+l+"."+f for l in ("scorer.1","scorer.3","act_head.2") for f in ("A","B")}
 if names!=expected:raise RuntimeError("SOURCE_TENSOR_SET")
 factors={};intervals=[]
 for k in sorted(names):
  item=header[k];a,b=item["data_offsets"]
  if item["dtype"]!="F32" or type(a) is not int or type(b) is not int or a<0 or b<a or b>len(raw_source)-start or a%4 or b%4:raise RuntimeError("SOURCE_HEADER")
  v=np.frombuffer(raw_source[start+a:start+b],dtype="<f4").copy().reshape(item["shape"])
  if not np.isfinite(v).all():raise RuntimeError("SOURCE_NONFINITE")
  factors[k]=v;intervals.append((a,b))
  same(v,arrays["source_factor__"+k],"SOURCE_FACTOR")
 intervals.sort()
 if intervals[0][0]!=0 or intervals[-1][1]!=9516 or any(a[1]!=b[0] for a,b in zip(intervals,intervals[1:])) or len(raw_source)-start!=9516:raise RuntimeError("SOURCE_PAYLOAD_COVERAGE")
 A=factors["model.act_head.2.A"];B=factors["model.act_head.2.B"]
 if A.shape!=(1,64) or B.shape!=(2,1) or not np.array_equal(B[0],-B[1]) or not np.count_nonzero(A):raise RuntimeError("CANONICAL_FAMILY")
 # Execute only the unchanged original class, PROFILE literal and norm_report AST.
 model_ast=ast.parse(sources["model.py"]);resident_ast=ast.parse(sources["resident_model.py"])
 profile_node=next(x for x in model_ast.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PROFILE" for t in x.targets))
 model_profile=ast.literal_eval(profile_node.value)
 cell_node=next(x for x in model_ast.body if isinstance(x,ast.ClassDef) and x.name=="TradingDecisionCell")
 norm_node=next(x for x in cell_node.body if isinstance(x,ast.FunctionDef) and x.name=="norm_report")
 action_node=next(x for x in resident_ast.body if isinstance(x,ast.ClassDef) and x.name=="MaskedActionLinear")
 env={"torch":torch,"nn":nn,"F":F,"ContractError":RuntimeError,"PROFILE":model_profile}
 exec(compile(ast.fix_missing_locations(ast.Module(body=[action_node,norm_node],type_ignores=[])),"<pinned-original-head-and-norm>","exec"),env)
 base=nn.Linear(256,2,dtype=torch.float32)
 with torch.no_grad():
  base.weight.copy_(torch.from_numpy(arrays["parent_act_head_2"]));base.bias.copy_(torch.from_numpy(arrays["act_final_base_bias"]))
 head=env["MaskedActionLinear"](base).eval()
 with torch.no_grad():head.A.copy_(torch.from_numpy(A));head.B.copy_(torch.from_numpy(B))
 arr=lambda v:v.detach().cpu().contiguous().numpy().copy()
 class FrozenMatrix:
  def __init__(self,a):self.a=torch.from_numpy(a)
  def full_effective_weight(self):return self.a
 layer_names=("scorer.1","scorer.3","act_head.2")
 parents={n:arrays["parent_"+n.replace(".","_")] for n in layer_names}
 source_matrices={n:arrays["source_"+n.replace(".","_")] for n in layer_names}
 for n in layer_names:
  for prefix,v in (("parent",parents[n]),("source",source_matrices[n])):
   key=prefix+"_"+n.replace(".","_")
   if list(v.shape)!=ref["arrays"][key]["shape"] or H(v.tobytes())!=ref["arrays"][key]["sha256"]:raise RuntimeError("MERGED_MATRIX_PIN")
 same(arr(head.full_effective_weight()),source_matrices["act_head.2"],"SOURCE_MERGE")
 original_holder=types.SimpleNamespace(adapters={n:(head if n=="act_head.2" else FrozenMatrix(source_matrices[n])) for n in layer_names},
  parent_effective={n:torch.from_numpy(parents[n]) for n in layer_names})
 exact_source={}
 for n in layer_names:
  exact_source[n]=exact_layer(source_matrices[n],parents[n])
  prior=ref["exact_squared_norms"][n]
  if exact_source[n]["q"]!=int(prior["denominator_scaled_2p298"]) or exact_source[n]["n"]!=int(prior["numerator_scaled_2p298"]):raise RuntimeError("SOURCE_EXACT_NORM_PIN")
  clock()
 source_norm=summarize_norm(exact_source);source_float_norm=env["norm_report"](original_holder)
 if not source_norm["all_layers_and_global_pass"] or not source_float_norm["within_profile"]:raise RuntimeError("SOURCE_PROFILE")
 qvals=[]
 with torch.no_grad():
  for i in range(40):
   clock();x=torch.from_numpy(hidden[i:i+1])
   R["baseline_head_attempts"]+=1;z=head(x);R["baseline_head_completed"]+=1
   same(arr(z).reshape(2),captured[i],"BASELINE_HEAD_%d"%i)
   # Verify the base operand, then obtain the pinned inner rank-one dot.
   operand=head.base(x);R["additional_base_linear_calls"]+=1
   same(arr(operand).reshape(2),base_logits[i],"BASE_OPERAND_%d"%i)
   q=F.linear(x.index_select(-1,head.col_index),head.A);R["feature_inner_linear_calls"]+=1
   if tuple(q.shape)!=(1,1) or not torch.isfinite(q).all():raise RuntimeError("INNER_FEATURE")
   qvals.append(float(q.item()))
 # The only original inference module is imported after exact input/code checks.
 sys.path.insert(0,str(runtime/"learn"))
 from laya_cell import resident_training_v2 as policy
 from laya_cell import resident_action_v2_research as action_policy
 from laya_cell import integrity
 for name,module in (("resident_training_v2.py",policy),("resident_action_v2_research.py",action_policy),("integrity.py",integrity)):
  if Path(module.__file__).resolve()!=runtime/"learn/laya_cell"/name:raise RuntimeError("IMPORTED_PATH")
  read(module.__file__,required[name],1048576)
 T=float(p["temperature"]);ys=[bool(v) for v in labels]
 offsets=[(float(v[0])-float(v[1]))/T for v in base_logits]
 features=[2*q/T for q in qvals]
 aq=sum(x*x for x in integers(A))
 qtotal=sum(v["q"] for v in exact_source.values())
 fixed=sum(exact_source[n]["n"] for n in ("scorer.1","scorer.3"))
 r2_scaled=min(Fraction(exact_source["act_head.2"]["q"],40000),Fraction(qtotal,160000)-fixed)
 if r2_scaled<0:raise RuntimeError("FIXED_SCORERS_LEAVE_NO_ACT_BUDGET")
 nominal_t2=r2_scaled/(2*aq)
 radius=(1-1e-4)*math.sqrt(float(nominal_t2))
 tsource=float(B[0,0]);t0=ns["projected"](tsource,radius)
 R["radius"]={"nominal_ACT_R_squared":rat(r2_scaled/Fraction(1<<298)),
  "A_squared_norm":rat(Fraction(aq,1<<298)),"nominal_t_squared":rat(nominal_t2),
  "work_radius_display":radius,"fixed_inset":1e-4,"radius_rounding":"F64 diagnostic; exact serialized admission enforced independently",
  "source_projection_applied":t0!=tsource,"source_inside_work_interval":abs(tsource)<=radius,
  "work_to_full_profile_completeness_claim":False}
 fit_started=time.monotonic()
 proposals={}
 for name,fn in (("direct",ns["direct"]),("projected_GD80",ns["projected_gradient"])):
  t=time.perf_counter();v=fn(offsets,features,ys,radius,t0);v["solver_seconds"]=time.perf_counter()-t
  v["diagnostics"]=ns["diagnostics"](v["t"],offsets,features,ys,radius);proposals[name]=v
 R["total_solver_seconds"]=time.monotonic()-fit_started
 def metrics(logits):
  z=torch.from_numpy(logits.copy());y=torch.tensor([0 if v else 1 for v in ys],dtype=torch.long)
  with torch.no_grad():
   inference=policy.action_inference(z,profile)
   scaled=z.double()/T;ce=F.cross_entropy(scaled,y,reduction="none")
   probability=torch.softmax(scaled,-1)[:,0]
   yy=torch.tensor(ys,dtype=torch.float64)
   brier=(probability-yy).square()
   raw=z.argmax(-1);correct=(raw==y)
  return {"frozen_T_mean_CE_F64":float(ce.mean()),"original_weighted_mean_CE_F64":.1*float(ce.mean()),
   "mean_binary_correctness_Brier_F64":float(brier.mean()),
   "raw_ACT_argmax_count":int((raw==0).sum()),"raw_argmax_correctness_count":int(correct.sum()),
   "recommendation_counts":{k:inference["recommendations"].count(k) for k in sorted(set(inference["recommendations"]))},
   "ood_abstentions":inference.get("ood_abstentions"),"probability_min":float(probability.min()),
   "probability_max":float(probability.max()),"frozen_profile_id":inference["frozen_profile_id"]},inference
 source_metrics,_=metrics(captured);R["source_metrics"]=source_metrics
 R["source_continuous_surrogate"]=ns["diagnostics"](tsource,offsets,features,ys,radius)
 R["projected_start_continuous_surrogate"]=ns["diagnostics"](t0,offsets,features,ys,radius)
 candidate_results={}
 bname="model.act_head.2.B";ba,bb=header[bname]["data_offsets"]
 allowed=set(range(start+ba,start+bb))
 for name,proposal in proposals.items():
  clock();t32=np.float32(proposal["t"])
  newB=np.array([[t32],[-t32]],dtype="<f4")
  if not np.isfinite(newB).all():raise RuntimeError("SERIALIZED_NONFINITE")
  edited=raw_source[:start+ba]+newB.tobytes()+raw_source[start+bb:]
  changed=[i for i,(a,b) in enumerate(zip(raw_source,edited)) if a!=b]
  if len(edited)!=len(raw_source) or not set(changed)<=allowed or edited[:start]!=raw_source[:start]:raise RuntimeError("EDIT_SCOPE")
  write(name+".safetensors",edited)
  # Admission and replay must consume the bytes actually committed to disk.
  serialized=read(str(OUT/(name+".safetensors")),H(edited),65536)
  if (len(serialized)!=len(raw_source) or serialized[:start]!=raw_source[:start]
   or serialized[:start+ba]!=raw_source[:start+ba] or serialized[start+bb:]!=raw_source[start+bb:]
   or json.loads(serialized[8:start])!=header):raise RuntimeError("SERIALIZED_PROTECTED_BYTES")
  diskB=np.frombuffer(serialized[start+ba:start+bb],dtype="<f4").copy().reshape(2,1)
  if not np.isfinite(diskB).all() or not np.array_equal(diskB[0],-diskB[1]):raise RuntimeError("SERIALIZED_B")
  with torch.no_grad():head.B.copy_(torch.from_numpy(diskB))
  actual=arr(head.full_effective_weight())
  exact={n:dict(exact_source[n]) for n in layer_names};exact["act_head.2"]=exact_layer(actual,parents["act_head.2"])
  en=summarize_norm(exact);fn=env["norm_report"](original_holder)
  admitted=en["all_layers_and_global_pass"] and fn["within_profile"]
  outcome={"candidate_sha256":H(serialized),"bytes":len(serialized),"changed_payload_bytes":len(changed),
   "serialized_readback":{"sha256":H(serialized),"bytes":len(serialized),"stable_fd_and_path_identity":True,
    "header_identical":True,"protected2377_words_identical":True,"B_loaded_from_actual_serialized_bytes":True},
   "changed_F32_words":sum(raw_source[start+i:start+i+4]!=edited[start+i:start+i+4] for i in range(0,9516,4)),
   "allowed_tensor":bname,"allowed_tensor_flat_indices":[0,1],"protected2377_words_and_header_identical":True,
   "A_fixed":True,"finite_factors":True,"antisymmetric_B":True,"exact_profile":en,"original_trainer_norm_report":fn,
   "budget_admitted":bool(admitted),"post_round_failure_policy":"NO_RETRY_OR_ADAPTIVE_SHRINK",
   "continuous_solver":{k:v for k,v in proposal.items() if k not in ("t","initial","bracket")},
   "candidate_values_public":False}
  if admitted:
   rows=[];replay_started=time.perf_counter()
   with torch.no_grad():
    for i in range(40):
     clock();R["candidate_head_attempts"]+=1
     z=head(torch.from_numpy(hidden[i:i+1]));R["candidate_head_completed"]+=1
     rows.append(arr(z).reshape(2))
   logits=np.stack(rows)
   if not np.isfinite(logits).all():raise RuntimeError("CANDIDATE_LOGITS_NONFINITE")
   outcome["head_replay_seconds"]=time.perf_counter()-replay_started
   outcome["metrics"],_=metrics(logits)
   outcome["raw_argmax_changed_from_source"]=int(np.sum(np.argmax(logits,axis=1)!=np.argmax(captured,axis=1)))
   outcome["logits_sha256"]=H(logits.tobytes());outcome["same_logits_as_source"]=logits.tobytes()==captured.tobytes()
   outcome["max_abs_logit_change"]=float(np.max(np.abs(logits.astype(np.float64)-captured.astype(np.float64))))
   buf=io.BytesIO();np.savez_compressed(buf,logits=logits,scalar_t=np.asarray(diskB[0,0]),B=diskB)
   private=buf.getvalue();write(name+"-private-head.npz",private);outcome["private_head_sha256"]=H(private)
  candidate_results[name]=outcome
 R["candidates"]=candidate_results
 R["candidate_same_sha"]=candidate_results["direct"]["candidate_sha256"]==candidate_results["projected_GD80"]["candidate_sha256"]
 pred=np.argmax(arrays["price_probs"],axis=1);targets=arrays["target_class"]
 source_correct=pred==targets
 R["target_identity_diagnostic"]={"labels_remain_original_parent_correct":True,
  "source_PRICE_winner_differs_from_stored_parent":int(np.sum(pred!=np.argmax(arrays["frozen_parent_probs"],axis=1))),
  "source_PRICE_correctness_disagrees_with_training_label":int(np.sum(source_correct!=labels)),
  "relabeling_or_population_change":False}
 for name,outcome in candidate_results.items():
  read(str(OUT/(name+".safetensors")),outcome["candidate_sha256"],65536)
  outcome["serialized_artifact_SHA_reverified_at_end"]=True
 for name,pin in required.items():read(runtime/"learn/laya_cell"/name,pin,1048576)
 read(c["source_adapter"],p["source_sha256"],65536)
 read(c["capture_receipt"],c["capture_receipt_sha256"],262144)
 read(c["capture_npz"],receipt["snapshot_sha256"],16*1048576)
 R.update(status="SUCCEEDED",capture_receipt_sha256=c["capture_receipt_sha256"],capture_source_sha256=c["capture_source_sha256"],
  capture_npz_sha256=receipt["snapshot_sha256"],source_adapter_sha256=p["source_sha256"],parent_adapter_sha256=p["parent_sha256"],
  source_code_sha256=c["source_sha256"],scalar_math_sha256=PIN_SCALAR,
  source_exact_profile=source_norm,source_original_trainer_norm_report=source_float_norm,
  source_head_bitwise_match_rows=40,source_base_operand_bitwise_match_rows=40,
  ordered_rows_digest=p["ordered_rows_digest"],numeric={"torch":torch.__version__,"numpy":np.__version__,
   "threads":torch.get_num_threads(),"interop_threads":torch.get_num_interop_threads(),"deterministic_algorithms":torch.are_deterministic_algorithms_enabled(),
   "cuda_initialized":torch.cuda.is_initialized(),"actual_head":"Pinned original MaskedActionLinear, single row CPU F32",
   "metrics":"F64 softmax/CE/Brier at original fixed T; original v2 inference for recommendations"},
  comparison_scope="Restricted fixed-A antisymmetric-B cached scalar family; historical40 training only",
  full_profile_global_optimality_claim=False,production_or_NDU_improvement_claim=False)
if __name__=="__main__":
 status=0
 try:main()
 except BaseException as exc:
  status=2;R.update(status="FAILED",error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
 R.update(seconds=time.monotonic()-START,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
 raw=(json.dumps(R,sort_keys=True,indent=2)+"\n").encode()
 if OUT is not None:
  try:write("RESULT.json",raw)
  except BaseException as exc:status=2;print(json.dumps({"result_write_failed":str(exc)}),flush=True)
 print(json.dumps({"status":R["status"],"result_sha256":H(raw),"result_bytes":len(raw),
  "encoder_forwards":R["encoder_forwards"],"baseline_head_completed":R["baseline_head_completed"],
  "candidate_head_completed":R["candidate_head_completed"],"seconds":R["seconds"],"error":R.get("error")}),flush=True)
 sys.exit(status)
