"""Call the actual frozen ACT inference function on captured logits, no encoder."""
from fractions import Fraction
import hashlib,io,json,os,resource,stat,sys,time,traceback
from pathlib import Path
os.environ.update(PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",
 MKL_NUM_THREADS="2",CUDA_VISIBLE_DEVICES="",HIP_VISIBLE_DEVICES="",ROCR_VISIBLE_DEVICES="",
 HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",USE_TF="0")
sys.dont_write_bytecode=True
START=time.monotonic();OUT=None
R={"schema":"wsp.r22.source94.original-v2-cached-inference.v1","encoder_forwards":0,
 "full_model_forwards":0,"ACT_neural_head_forwards":0,"optimizer_steps":0,
 "production_writes":False,"new_labels_or_holdout":False}
def sha(x):return hashlib.sha256(x).hexdigest()
def snapshot(path,expected,maximum):
 p=Path(path)
 if not p.is_absolute() or p.resolve()!=p:raise RuntimeError("PATH_IDENTITY")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
 try:
  b=os.fstat(fd)
  if not stat.S_ISREG(b.st_mode) or b.st_size>maximum:raise RuntimeError("SIZE_OR_TYPE")
  raw=b""
  while True:
   z=os.read(fd,1048576)
   if not z:break
   raw+=z
  a=os.fstat(fd);ident=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
  if ident(a)!=ident(b) or sha(raw)!=expected:raise RuntimeError("PIN_CHANGED")
  return raw
 finally:os.close(fd)
def write(name,data):
 p=OUT/name
 with p.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
 p.chmod(0o600)
def ratio(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator),"display_only":float(x)}
def main():
 global OUT
 c=json.loads(sys.stdin.read());pt=c["protocol_text"].encode()
 if sha(pt)!=c["protocol_sha256"]:raise RuntimeError("LOCK_PIN")
 proto=json.loads(pt)
 code=sys.orig_argv[sys.orig_argv.index("-c")+1].encode()
 if sha(code)!=c["source_sha256"]:raise RuntimeError("CODE_PIN")
 out=Path(c["output"])
 if not out.is_absolute() or out.parent.resolve()!=out.parent:raise RuntimeError("OUTPUT_PARENT")
 out.mkdir(mode=0o700,exist_ok=False);OUT=out;write("LOCK.json",pt);write("infer.py",code)
 avail=next(int(x.split()[1])*1024 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
 if avail<1024**3:raise RuntimeError("MEMAVAILABLE_BELOW_1GIB")
 R["memavailable_before_import"]=avail
 runtime=Path(c["runtime"])
 for rel,pin in proto["code_pins"].items():snapshot(runtime/rel,pin,1048576)
 candidate=json.loads(snapshot(c["candidate"],proto["candidate_sha256"],1048576))
 profile=candidate["action_training_profile"]
 if profile["profile_id"]!=proto["profile_id"] or profile["action_temperature_training_only"]!=proto["temperature"]:
  raise RuntimeError("ACTION_PROFILE_IDENTITY")
 if candidate["adapter_sha256"]!=proto["source_adapter_sha256"]:raise RuntimeError("ADAPTER_IDENTITY")
 payloads={role:snapshot(c[role],pin,1048576) for role,pin in proto["npz_pins"].items()}
 import numpy as np
 import torch
 if torch.__version__!="2.13.0+rocm7.14.0" or np.__version__!="2.4.1":raise RuntimeError("NUMERIC_VERSION")
 torch.set_num_threads(2);torch.set_num_interop_threads(1)
 sys.path.insert(0,str(runtime/"learn"))
 from laya_cell import resident_training_v2 as policy
 from laya_cell import resident_action_v2_research as action_impl
 from laya_cell import integrity
 actual_modules={"learn/laya_cell/resident_training_v2.py":policy,
  "learn/laya_cell/resident_action_v2_research.py":action_impl,"learn/laya_cell/integrity.py":integrity}
 for rel,mod in actual_modules.items():
  if Path(mod.__file__).resolve()!=runtime/rel:raise RuntimeError("IMPORTED_MODULE_PATH")
  snapshot(mod.__file__,proto["code_pins"][rel],1048576)
 reports={};raw_logits={}
 for role,raw in payloads.items():
  with np.load(io.BytesIO(raw),allow_pickle=False) as z:a=np.array(z["act_logits"],copy=True)
  if a.shape!=(4,2) or a.dtype!=np.float32 or not np.isfinite(a).all() or sha(a.tobytes())!=proto["logits_raw_sha256"][role]:
   raise RuntimeError("LOGIT_ARRAY")
  with torch.no_grad():report=policy.action_inference(torch.from_numpy(a),profile)
  reports[role]=report;raw_logits[role]=[[float(x) for x in row] for row in a]
 br=c["exact_box_result_text"].encode()
 if sha(br)!=proto["exact_box_result_sha256"]:raise RuntimeError("BOX_RESULT_PIN")
 box=json.loads(br);T=Fraction(profile["action_temperature_training_only"])
 if T<=0:raise RuntimeError("NONPOSITIVE_T")
 bounds=[]
 for row in box["exact_rational_outer_rows"]:
  low,up=row["all_probability_and_ACT_budget_margin_interval"]
  L=Fraction(int(low["numerator"]),int(low["denominator"]))
  U=Fraction(int(up["numerator"]),int(up["denominator"]))
  if L>U:raise RuntimeError("BOUND_ORDER")
  bounds.append({"state":row["state_index"],"margin_over_T_lower":ratio(L/T),"margin_over_T_upper":ratio(U/T),
   "strict_upper_less_than_four_thirds":bool(3*U<4*T),
   "entire_interval_within_ten_T_OOD_gate":bool(max(abs(L),abs(U))<=10*T),
   "real_family_recommendation":"ESCALATE_RESEARCH_ONLY" if 3*U<4*T and max(abs(L),abs(U))<=10*T else "NOT_PROVED",
   "physical_FP32_family_certificate":False})
 for rel,pin in proto["code_pins"].items():snapshot(runtime/rel,pin,1048576)
 R.update(status="SUCCEEDED",protocol_sha256=c["protocol_sha256"],source_sha256=c["source_sha256"],
  candidate_sha256=proto["candidate_sha256"],source_adapter_sha256=proto["source_adapter_sha256"],
  actual_profile=profile,temperature_exact=ratio(T),raw_logits=raw_logits,
  actual_original_function_reports=reports,
  parent_report_scope="Parent captured logits fed to SOURCE candidate frozen profile for a comparator only, not claimed original parent deployed-policy output",
  exact_real_actual_threshold_bounds=bounds,
  exact_threshold_proof="e<3, so exp(4/3)^3=e^4<81<125=5^3; thus m/T<4/3 implies sigmoid(m/T)<5/6",
  code_pins=proto["code_pins"],npz_pins=proto["npz_pins"],
  same_function_and_same_frozen_temperature_for_training_and_inference=True,
  prior_probability_calibration_claim=False,price_label_quality_or_NDU_claim=False,
  numpy=np.__version__,torch=torch.__version__,torch_cuda_initialized=torch.cuda.is_initialized(),
  transforms_or_Laya_model_constructed=False)
if __name__=="__main__":
 code=0
 try:main()
 except BaseException as e:
  code=2;R.update(status="FAILED",error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
 R.update(seconds=time.monotonic()-START,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
 data=(json.dumps(R,sort_keys=True,indent=2)+"\n").encode()
 if OUT is not None:
  try:write("RESULT.json",data)
  except BaseException as e:code=2;print(json.dumps({"write_error":str(e)}),flush=True)
 print(json.dumps({"status":R["status"],"result_sha256":sha(data),"result_bytes":len(data),
  "seconds":R["seconds"],"peak_rss_bytes":R["peak_rss_bytes"],"error":R.get("error")}),flush=True)
 sys.exit(code)
