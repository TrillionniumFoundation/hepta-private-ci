"""One bounded source94 capture of the original40 closed ACT states.
No optimizer or quality fitting. Original runtime/model code stays untouched.
"""
from __future__ import annotations
import hashlib,io,json,os,resource,stat,sys,time,traceback
from pathlib import Path
os.environ.update(PYTHONDONTWRITEBYTECODE="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",
 USE_TF="0",TOKENIZERS_PARALLELISM="false",OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",
 OPENBLAS_NUM_THREADS="2",CUDA_VISIBLE_DEVICES="",HIP_VISIBLE_DEVICES="",ROCR_VISIBLE_DEVICES="")
sys.dont_write_bytecode=True
START=time.monotonic();OUT=None
PIN_PROTOCOL="55e6d5ea1171c9c031168b3de2cff0781f02ec868af412c5946287759f27e5b5"
R={"schema":"wsp.r22.closed-ACT40-capture-result.v1","protocol_sha256":PIN_PROTOCOL,
 "attempted_model_forwards":0,"model_forward_count":0,"accepted_rows":0,
 "accepted_capture":False,"optimizer_steps":0,"quality_metrics_computed":False,
 "source_model_modified":False,"production_writes":False,"new_holdout":False}
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda v:H(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def snap(path,maximum,keep=True):
 p=Path(path)
 if not p.is_absolute() or p.resolve()!=p:raise RuntimeError("PATH_IDENTITY")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
 try:
  a=os.fstat(fd)
  if not stat.S_ISREG(a.st_mode) or a.st_size>maximum or a.st_nlink!=1:raise RuntimeError("INPUT_TYPE_SIZE_LINKS")
  parts=[];hash0=hashlib.sha256()
  while True:
   x=os.read(fd,1048576)
   if not x:break
   hash0.update(x)
   if keep:parts.append(x)
  stamp=lambda z:(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
  b=os.fstat(fd)
  if stamp(a)!=stamp(b) or stamp(b)!=stamp(p.lstat()):raise RuntimeError("INPUT_CHANGED")
  return b"".join(parts) if keep else None,{"sha256":hash0.hexdigest(),"bytes":a.st_size,"version":list(stamp(a))}
 finally:os.close(fd)
def write(name,raw):
 if OUT is None or Path(name).name!=name:raise RuntimeError("OUTPUT_NAME")
 fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC,0o600)
 try:
  view=memoryview(raw)
  while view:
   n=os.write(fd,view);view=view[n:]
  os.fsync(fd)
 finally:os.close(fd)
def event(name,**kw):print(json.dumps({"event":name,**kw},sort_keys=True),flush=True)
def avail():
 return next(int(x.split()[1])*1024 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
def clock():
 if time.monotonic()-START>240:raise RuntimeError("COOPERATIVE_TIME_LIMIT")
def main():
 global OUT
 c=json.loads(sys.stdin.read());raw=c["protocol_text"].encode()
 if H(raw)!=PIN_PROTOCOL:raise RuntimeError("LOCK_PIN")
 p=json.loads(raw)
 code=sys.orig_argv[sys.orig_argv.index("-c")+1].encode()
 if H(code)!=c["source_sha256"]:raise RuntimeError("CODE_PIN")
 e=c["experiment_text"].encode()
 if H(e)!="74f1ac4363f01e6634b331c0e08448bf7580bb35dd61b533c791ac0fa7bfa3b7" or H(e)!=c["experiment_sha256"]:raise RuntimeError("EXPERIMENT_PIN")
 ep=json.loads(e)
 if ep["capture_protocol_sha256"]!=PIN_PROTOCOL:raise RuntimeError("EXPERIMENT_CAPTURE_BINDING")
 nraw=c["norm_reference_text"].encode()
 if H(nraw)!=p["norm_reference_sha256"]:raise RuntimeError("NORM_REFERENCE_PIN")
 normref=json.loads(nraw)
 out=Path(c["output"])
 if not out.is_absolute() or out.parent.resolve()!=out.parent:raise RuntimeError("OUTPUT_PARENT")
 out.mkdir(mode=0o700,exist_ok=False);OUT=out
 write("CAPTURE_LOCK.json",raw);write("EXPERIMENT_LOCK.json",e);write("capture40.py",code)
 R.update(source_sha256=c["source_sha256"],experiment_sha256=c["experiment_sha256"],
 source_adapter_sha256=p["source_adapter_sha256"],parent_adapter_sha256=p["parent_adapter_sha256"])
 R["memavailable_before_import"]=avail()
 if R["memavailable_before_import"]<4*1024**3:raise RuntimeError("MEMAVAILABLE_4GIB")
 event("start",memavailable=R["memavailable_before_import"])
 inputs={};initial={}
 if set(c["inputs"])!=set(p["pinned_input_sha256"]):raise RuntimeError("INPUT_ROLE_SET")
 for role,x in c["inputs"].items():
  b,info=snap(x["path"],x["max_bytes"])
  if info["sha256"]!=p["pinned_input_sha256"][role]:raise RuntimeError("PIN_"+role)
  inputs[role]=b;initial[role]=info
 job=json.loads(inputs["job"]);candidate=json.loads(inputs["candidate"])
 closed_raw,closed_info=snap(job["closed_action_source"],2097152)
 if closed_info["sha256"]!=p["closed_source_sha256"] or job["closed_action_source_sha256"]!=p["closed_source_sha256"]:raise RuntimeError("CLOSED_SOURCE_PIN")
 closed=json.loads(closed_raw)
 if (closed["source_id"]!=p["closed_source_id"] or closed["source_id"]!=D({k:v for k,v in closed.items() if k!="source_id"})
  or candidate["closed_action_source_id"]!=closed["source_id"] or job["closed_action_source_id"]!=closed["source_id"]):
  raise RuntimeError("CLOSED_SOURCE_ID")
 ids=closed["calibration_row_ids"];by={x["row_id"]:x for x in closed["closed_source"]["rows"]}
 if len(ids)!=40 or len(set(ids))!=40 or D(ids)!=p["selected_order_digest"]:raise RuntimeError("FORTY_ORDER")
 selected=[by[k] for k in ids];cutoff=closed["training_cutoff_ms"]
 if any(not(x["anchor_ms"]<x["future_outcome_available_ms"]<=cutoff) or type(x["parent_correct"]) is not bool
  or x["parent_correct"]!=(max(range(7),key=lambda k:x["frozen_parent_probs"][k])==x["target_class"]) for x in selected):
  raise RuntimeError("ORIGINAL_LABEL_CLOCK")
 if sum(x["parent_correct"] for x in selected)!=20:raise RuntimeError("LABEL_COUNTS")
 action_profile=candidate["action_training_profile"]
 if (action_profile["profile_id"]!=p["profile_id"] or action_profile["training_row_ids_digest"]!=p["selected_order_digest"]
  or action_profile["action_temperature_training_only"]!=p["temperature"]
  or candidate["adapter_sha256"]!=p["source_adapter_sha256"]):raise RuntimeError("CANDIDATE_PROFILE")
 original_pins=closed["original_file_pins"]
 if not 1<=len(original_pins)<=160:raise RuntimeError("ORIGINAL_FILE_COUNT")
 evalroot=Path(closed["evaluation_root"]);originals={};total=0
 for pin in original_pins:
  path=Path(pin["path"]);relative=path.relative_to(evalroot)
  if len(relative.parts)!=2 or relative.name not in ("plan.json","qualification.json") and not (relative.name.startswith(("prediction-","outcome-")) and relative.suffix==".json"):
   raise RuntimeError("ORIGINAL_PATH_SCOPE")
  _,info=snap(path,1048576,False)
  if info["sha256"]!=pin["sha256"]:raise RuntimeError("ORIGINAL_FILE_PIN")
  total+=info["bytes"]
  if total>32*1048576:raise RuntimeError("ORIGINAL_TOTAL_CAP")
  originals[str(path)]=info;clock()
 if len(originals)!=len(original_pins):raise RuntimeError("ORIGINAL_DUPLICATE_PATH")
 runtime=Path(job["runtime_directory"]);runtime_before={}
 for rel,pin in job["runtime_sha256"].items():
  if not rel.endswith(".py"):continue
  if Path(rel).is_absolute() or ".." in Path(rel).parts or Path(rel).parts[0] not in ("learn","scripts"):raise RuntimeError("RUNTIME_PATH")
  _,info=snap(runtime/rel,2097152,False)
  if info["sha256"]!=pin:raise RuntimeError("RUNTIME_SHA")
  runtime_before[rel]=info
 for rel,key in [("model.py","model_source_sha256"),("resident_model.py","resident_model_source_sha256"),("dataset.py","dataset_source_sha256")]:
  if job["runtime_sha256"]["learn/laya_cell/"+rel]!=p[key]:raise RuntimeError("REQUIRED_RUNTIME_SOURCE")
 sys.path.insert(0,str(runtime/"learn"))
 import numpy as np
 import torch
 if np.__version__!=p["numeric"]["numpy"] or torch.__version__!=p["numeric"]["torch"]:raise RuntimeError("NUMERIC_VERSION")
 torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
 from safetensors.torch import load as stload
 from laya_cell.integrity import CODE_BLOBS,git_blob,read_json
 from laya_cell.dataset import encode_rows
 from laya_cell import resident_closed_action_training as original_closed
 from laya_cell.model import load_verified_laya
 from laya_cell.resident_model import ResidentDecisionCell
 original_closed.check_source(closed,verify_originals=False)
 original_closed.check_profile_source(closed,action_profile)
 # check_source(..., False) plus explicit pinned files above deliberately avoids
 # a broad contemporary evaluation scan or a parent-cache compute fallback.
 parent_result=json.loads(inputs["parent_act_receipt"])
 if not parent_result["accepted_capture"] or parent_result["model_forward_count"]!=4 or not parent_result["parent_ACT_B_zero"]:raise RuntimeError("PARENT_CAPTURE")
 with np.load(io.BytesIO(inputs["parent_act_capture"]),allow_pickle=False) as z:pa={k:np.array(z[k],copy=True) for k in z.files}
 if set(pa)!=set(parent_result["arrays"]):raise RuntimeError("PARENT_ARRAY_SET")
 for k,a in pa.items():
  pin=parent_result["arrays"][k]
  if list(a.shape)!=pin["shape"] or str(a.dtype)!=pin["dtype"] or H(a.tobytes())!=pin["raw_c_order_sha256"] or not np.isfinite(a).all():raise RuntimeError("PARENT_ARRAY_PIN")
 R["memavailable_before_model"]=avail()
 if R["memavailable_before_model"]<4*1024**3:raise RuntimeError("MEMAVAILABLE_MODEL_4GIB")
 basedir=Path(job["base_directory"])
 manifest_raw,base_manifest_pin=snap(basedir/"base-manifest.json",1048576)
 if base_manifest_pin["sha256"]!=p["base_manifest_sha256"]:raise RuntimeError("BASE_MANIFEST")
 raw_model,tok,base_id=load_verified_laya(basedir,json.loads(manifest_raw),enforce_gpu=False)
 R["model_loaded"]=True
 if base_id!=p["base_id"]:raise RuntimeError("BASE_ID")
 import laya
 upstream={}
 for name,blob in CODE_BLOBS.items():
  path=Path(laya.__file__).parent/name;b,info=snap(path,1048576)
  if git_blob(b)!=blob:raise RuntimeError("UPSTREAM_BLOB")
  upstream[str(path)]=info
 if H((Path(laya.__file__).parent/"common.py").read_bytes())!=p["upstream_common_sha256"]:raise RuntimeError("COMMON")
 parent=stload(inputs["parent"]);source=stload(inputs["source"])
 cell=ResidentDecisionCell(raw_model,base_id);cell.restore_parent(parent,allow_scorer_only=True);cell.eval()
 arr=lambda v:v.detach().cpu().contiguous().numpy().copy()
 def same(a,b,reason):
  if a.dtype!=b.dtype or a.shape!=b.shape or a.tobytes()!=b.tobytes():raise RuntimeError("EXACT_"+reason)
 complete_parent=cell.trainable_state()
 if set(source)!=set(complete_parent) or len(source)!=6:raise RuntimeError("SOURCE_MASK")
 for k,v in complete_parent.items():same(arr(v),pa["parent_factor__"+k],"PARENT_"+k)
 if torch.count_nonzero(complete_parent["model.act_head.2.B"]).item()!=0:raise RuntimeError("PARENT_B")
 for name,value in (("act_first_weight",cell.model.act_head[0].weight),("act_first_bias",cell.model.act_head[0].bias),
   ("act_final_base_weight",cell.model.act_head[2].base.weight),("act_final_base_bias",cell.model.act_head[2].base.bias)):
  same(arr(value),pa[name],"BASE_"+name)
 matrices={}
 for name,a in cell.adapters.items():
  key="parent_"+name.replace(".","_");v=arr(a.full_effective_weight())
  if H(v.tobytes())!=normref["arrays"][key]["sha256"]:raise RuntimeError("PARENT_MERGED_PIN")
  matrices[key]=v
 cell.restore_trainable(source);cell.eval()
 for name,a in cell.adapters.items():
  key="source_"+name.replace(".","_");v=arr(a.full_effective_weight())
  if H(v.tobytes())!=normref["arrays"][key]["sha256"]:raise RuntimeError("SOURCE_MERGED_PIN")
  matrices[key]=v
 initial_factors={k:arr(v).tobytes() for k,v in cell.trainable_state().items()}
 if any(x.dtype!=torch.float32 or x.device.type!="cpu" for x in cell.parameters()) or any(m.training for m in cell.modules()):raise RuntimeError("MODEL_NUMERIC_MODE")
 R["initial_source_trainer_norm_report"]=cell.norm_report()
 if not R["initial_source_trainer_norm_report"]["within_profile"]:raise RuntimeError("SOURCE_NORM_REJECT")
 accepted=[];row_evidence=[]
 event("verified_loaded",seconds=time.monotonic()-START,selected_rows=40)
 with torch.no_grad():
  for i,row in enumerate(selected):
   clock()
   if R["attempted_model_forwards"]>=40:raise RuntimeError("FORWARD_CAP")
   batch=encode_rows(tok,[row])
   nt=int(batch["input_ids"].shape[-1])
   if batch["input_ids"].ndim!=2 or batch["input_ids"].shape[0]!=1 or not 1<=nt<=1024:raise RuntimeError("TOKEN_SHAPE")
   if tuple(batch["marker_mask"].shape)!=(1,7) or not bool(batch["marker_mask"].all()):raise RuntimeError("MARKER_MASK")
   seen={}
   def save(k,v):
    if k in seen:raise RuntimeError("DUPLICATE_TAP")
    seen[k]=v.detach().clone();return None
   def pre(k):
    def hook(_m,args):save(k,args[0]);return None
    return hook
   def post(k):
    def hook(_m,_args,v):save(k,v);return None
    return hook
   hooks=[cell.model.act_head[0].register_forward_pre_hook(pre("act_input")),
    cell.model.act_head[0].register_forward_hook(post("act_pre")),
    cell.model.act_head[1].register_forward_hook(post("act_hidden")),
    cell.model.act_head[2].register_forward_pre_hook(pre("act_final_input")),
    cell.model.act_head[2].base.register_forward_hook(post("act_base_logits")),
    cell.model.act_head[2].register_forward_hook(post("act_logits"))]
   try:
    R["attempted_model_forwards"]+=1;event("forward_started",index=i,attempts=R["attempted_model_forwards"])
    price,action=cell(**batch);R["model_forward_count"]+=1
   finally:
    for hook in hooks:hook.remove()
   expected={"act_input","act_pre","act_hidden","act_final_input","act_base_logits","act_logits"}
   if set(seen)!=expected:raise RuntimeError("TAP_SET")
   obs={k:arr(v).squeeze(0) for k,v in seen.items()}
   obs["price_logits"]=arr(price).squeeze(0);obs["price_probs"]=arr(price.softmax(-1)).squeeze(0)
   same(obs["act_hidden"],obs["act_final_input"],"HIDDEN_INPUT")
   same(obs["act_logits"],arr(action).squeeze(0),"ACT_OUTPUT")
   if obs["act_input"].shape!=(772,) or obs["act_hidden"].shape!=(256,) or obs["act_logits"].shape!=(2,) or obs["act_base_logits"].shape!=(2,) or obs["price_logits"].shape!=(7,):raise RuntimeError("ROW_SHAPE")
   if any(v.dtype!=np.float32 or not np.isfinite(v).all() for v in obs.values()):raise RuntimeError("ROW_FINITE_F32")
   obs["parent_correct"]=np.asarray(row["parent_correct"],dtype=np.bool_)
   obs["target_class"]=np.asarray(row["target_class"],dtype=np.int64)
   obs["frozen_parent_probs"]=np.asarray(row["frozen_parent_probs"],dtype=np.float64)
   b=io.BytesIO();np.savez_compressed(b,**obs);payload=b.getvalue()
   write("private-row-%02d.npz"%i,payload)
   accepted.append(obs);R["accepted_rows"]+=1
   row_evidence.append({"index":i,"tokens":nt,"input_ids_sha256":H(arr(batch["input_ids"]).tobytes()),
    "attention_mask_sha256":H(arr(batch["attention_mask"]).tobytes()),"private_row_npz_sha256":H(payload),
    "private_row_npz_bytes":len(payload),"hidden_stride":list(seen["act_hidden"].stride()),
    "base_logits_stride":list(seen["act_base_logits"].stride())})
   event("row_accepted",index=i,accepted_rows=R["accepted_rows"])
 cell.assert_frozen()
 if any(arr(v).tobytes()!=initial_factors[k] for k,v in cell.trainable_state().items()):raise RuntimeError("SOURCE_MUTATED")
 if any(arr(v).tobytes()!=pa["parent_factor__"+k].tobytes() for k,v in complete_parent.items()):raise RuntimeError("SAVED_PARENT_MUTATED")
 for rel,info in runtime_before.items():
  _,after=snap(runtime/rel,2097152,False)
  if after!=info:raise RuntimeError("RUNTIME_CHANGED")
 for path,info in upstream.items():
  _,after=snap(path,1048576,False)
  if after!=info:raise RuntimeError("UPSTREAM_CHANGED")
 for path,info in originals.items():
  _,after=snap(path,1048576,False)
  if after!=info:raise RuntimeError("ORIGINAL_CHANGED")
 for role,x in c["inputs"].items():
  _,after=snap(x["path"],x["max_bytes"],False)
  if after!=initial[role]:raise RuntimeError("INPUT_CHANGED")
 _,after=snap(job["closed_action_source"],2097152,False)
 if after!=closed_info:raise RuntimeError("CLOSED_CHANGED")
 _,base=snap(basedir/"model.safetensors",1024**3,False)
 if base["sha256"]!=p["base_sha256"]:raise RuntimeError("BASE_CHANGED")
 arrays={k:np.stack([v[k] for v in accepted]) for k in accepted[0]}
 arrays.update(matrices);arrays["act_final_base_bias"]=arr(cell.model.act_head[2].base.bias)
 arrays.update({"source_factor__"+k:arr(v) for k,v in source.items()})
 if len(accepted)!=40 or R["attempted_model_forwards"]!=40 or R["model_forward_count"]!=40:raise RuntimeError("FORTY_NOT_COMPLETE")
 buf=io.BytesIO();np.savez_compressed(buf,**arrays);payload=buf.getvalue()
 write("act40_snapshot.npz",payload)
 write("private-ordered-rows.json",json.dumps({"row_ids":ids,"source_id":closed["source_id"],"ordered_digest":D(ids)},sort_keys=True).encode()+b"\n")
 R.update(accepted_capture=True,selected_order_digest=D(ids),closed_source_id=closed["source_id"],labels={"ACT_correct":20,"ESCALATE_wrong":20},
  initial_source_factor_payloads={k:H(v) for k,v in initial_factors.items()},
  source_adapter_sha256=p["source_adapter_sha256"],base_sha256=p["base_sha256"],base_id=base_id,
  original_selected_files_rehashed=len(originals),original_selected_bytes_rehashed=total,
  runtime_python_files_verified=len(runtime_before),upstream_verified=True,all_source_files_unchanged=True,
  complete_source_and_parent_merged_matrices_match_prior_capture=True,
  pretrained_frozen_tensors_unchanged=True,source_factors_unchanged=True,
  torch=torch.__version__,numpy=np.__version__,torch_deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
  torch_matmul_precision=torch.get_float32_matmul_precision(),cuda_initialized=torch.cuda.is_initialized(),
  rows=row_evidence,snapshot_sha256=H(payload),snapshot_bytes=len(payload),
  arrays={k:{"shape":list(v.shape),"dtype":str(v.dtype),"sha256":H(v.tobytes())} for k,v in arrays.items()},
  scope="Original40 already-trained balanced ACT states; not newholdout/natural394 calibration/NDU",
  old_four_PRICE_states_reexecuted=False,additional_ACT_head_forwards=0,model_mode="CPU eval/no_grad",
  original_GPU_training_bitwise_equivalence=False)
if __name__=="__main__":
 status=0
 try:main();R["status"]="SUCCEEDED"
 except BaseException as exc:
  status=2;R.update(status="FAILED",error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
 R.update(seconds=time.monotonic()-START,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
 raw=(json.dumps(R,sort_keys=True,indent=2)+"\n").encode()
 if OUT is not None:
  try:write("RESULT.json",raw)
  except BaseException as exc:status=2;event("result_write_failed",error=str(exc))
 event("terminal",status=R["status"],accepted=R["accepted_capture"],attempted=R["attempted_model_forwards"],
  completed=R["model_forward_count"],accepted_rows=R["accepted_rows"],result_sha256=H(raw),
  snapshot_sha256=R.get("snapshot_sha256"),seconds=R["seconds"],peak_rss_bytes=R["peak_rss_bytes"])
 sys.exit(status)
