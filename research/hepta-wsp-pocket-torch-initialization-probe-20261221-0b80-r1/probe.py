"""Independent 0-tail initialization metadata probe.
No checkpoint reads, Tensor forward, model/optimizer/DP, cuda enumeration or GPU allocation request.
The original 552 event remains FAILED regardless of this diagnostic.
"""
from pathlib import Path
import argparse,contextlib,hashlib,importlib,importlib.metadata,io,json,os,resource,signal,sys,time,traceback
def sha(b):return hashlib.sha256(b).hexdigest()
def jb(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def main():
 ap=argparse.ArgumentParser()
 for k in ("protocol","protocol-sha","source-sha","out"):ap.add_argument("--"+k,required=True)
 a=ap.parse_args();raw=Path(a.protocol).read_bytes();assert sha(raw)==a.protocol_sha;p=json.loads(raw)
 assert p["status"]=="FROZEN_APPROVED_ONCE" and sha(Path(__file__).read_bytes())==a.source_sha==p["source_sha256"]
 assert sys.version_info[:3]==(3,14,4)
 for k,v in p["environment"].items():assert os.environ.get(k)==v
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 out=Path(a.out);out.mkdir(exist_ok=False,mode=0o700);records=[];torch=None;np=None;start=time.monotonic();cpu=time.process_time()
 def write(name,b):
  assert sum(x["bytes"] for x in records)+len(b)<=2097152
  with (out/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
  records.append({"name":name,"bytes":len(b),"sha256":sha(b)})
 def snap():
  fds=[]
  for fd in sorted(Path("/proc/self/fd").iterdir(),key=lambda f:int(f.name)):
   try:
    target=os.readlink(fd);st=fd.stat()
   except FileNotFoundError:continue
   fds.append({"fd":int(fd.name),"target":target,"mode":st.st_mode,"rdev_major":os.major(st.st_rdev),"rdev_minor":os.minor(st.st_rdev)})
  gpu=[x for x in fds if x["target"]=="/dev/kfd" or x["target"].startswith("/dev/dri/")]
  maps=Path("/proc/self/maps").read_text();assert len(maps)<2097152
  libs=sorted({line.split(maxsplit=5)[-1] for line in maps.splitlines() if any(k in line.lower() for k in ("libtorch_hip","amdhip","rocshmem","hsa-runtime","rocblas","hipblas"))})
  return {"cuda_is_initialized":None if torch is None else bool(torch.cuda.is_initialized()),"fds":fds,"GPU_fds":gpu,"loaded_GPU_library_paths":libs,
   "affinity":sorted(os.sched_getaffinity(0)),"does_not_enumerate_GPU_devices":True}
 events=[]
 def step(name,fn):
  before=snap();t=time.monotonic();ret=fn();after=snap()
  event={"step":name,"before":before,"after":after,"wall_seconds":time.monotonic()-t,"return_metadata":ret}
  events.append(event);write(f"{len(events):02d}_{name}.json",jb(event));print(json.dumps({"step":name,"cuda_is_initialized":after["cuda_is_initialized"],"GPU_fds":after["GPU_fds"]}),flush=True)
 def import_np():
  nonlocal np
  np=importlib.import_module("numpy");assert np.__version__=="2.4.1";return {"version":np.__version__}
 def import_torch():
  nonlocal torch
  torch=importlib.import_module("torch");assert torch.__version__=="2.13.0+rocm7.14.0";return {"version":torch.__version__,"hip_build":torch.version.hip}
 def distribution():
  t=importlib.metadata.distribution("torch").read_text("METADATA").encode()
  assert sha(t)==p["torch_metadata_sha256"];return {"torch_METADATA_sha256":sha(t)}
 def rng_metadata():
  # Official CPU RNG-state accessor; inspect attributes only, no .clone/.numpy/math/forward.
  r=torch.get_rng_state();assert r.device.type=="cpu"
  return {"device_type":r.device.type,"dtype":str(r.dtype),"shape":list(r.shape),"random_draw_requested":False}
 def numpy_config():
  s=io.StringIO()
  with contextlib.redirect_stdout(s):np.show_config()
  b=s.getvalue().encode();write("NUMPY_CONFIG.txt",b);return {"sha256":sha(b),"bytes":len(b)}
 def torch_config():
  b=torch.__config__.show().encode();write("TORCH_CONFIG.txt",b);return {"sha256":sha(b),"bytes":len(b)}
 write("FREEZE.json",jb({"protocol_sha256":sha(raw),"source_sha256":a.source_sha,"argv":sys.argv,"python":sys.version,"utc_unix_seconds":time.time(),
  "scope":"New process initialization diagnostic only; cannot retrospectively change original run or assert its failed subpredicate."}))
 resource.setrlimit(resource.RLIMIT_CPU,(60,61));signal.signal(signal.SIGALRM,lambda s,f:(_ for _ in ()).throw(TimeoutError("WALL_60")));signal.alarm(60)
 result={"status":"FAILED","new_tail":0,"new_tensor_forward":0,"new_encoder":0,"new_fit":0,"new_DP":0,"checkpoint_files_read":0,"GPU_allocation_requests":0}
 try:
  step("package_metadata",distribution);step("numpy_import",import_np);step("torch_import",import_torch)
  step("num_threads",lambda:torch.set_num_threads(1));step("interop_threads",lambda:torch.set_num_interop_threads(1))
  step("default_dtype",lambda:torch.set_default_dtype(torch.float32));step("default_device_cpu",lambda:torch.set_default_device("cpu"))
  step("deterministic_algorithms",lambda:torch.use_deterministic_algorithms(True));step("matmul_precision",lambda:torch.set_float32_matmul_precision("highest"))
  step("cpu_autocast_query",lambda:{"enabled":bool(torch.is_autocast_enabled("cpu"))})
  step("CPU_rng_state_metadata",rng_metadata)
  # Original tensor construction and all forward operations are deliberately absent.
  step("numpy_show_config",numpy_config);step("torch_show_config",torch_config)
  step("metadata_getters",lambda:{"threads":torch.get_num_threads(),"interop_threads":torch.get_num_interop_threads(),
   "deterministic":torch.are_deterministic_algorithms_enabled(),"mkldnn_enabled":torch.backends.mkldnn.enabled,
   "matmul_precision":torch.get_float32_matmul_precision(),"default_dtype":str(torch.get_default_dtype())})
  step("CPU_rng_state_metadata_after",rng_metadata)
  result["status"]="METADATA_PROBE_COMPLETE"
 except BaseException as ex:result["error"]={"type":type(ex).__name__,"message":str(ex),"traceback":traceback.format_exc()}
 finally:
  signal.alarm(0);result["final_snapshot"]=snap();result["completed_steps"]=len(events)
  result["first_after_step_with_GPU_state"]=next((x["step"] for x in events if x["after"]["cuda_is_initialized"] or x["after"]["GPU_fds"]),None)
  result["cpu_seconds"]=time.process_time()-cpu;result["wall_seconds"]=time.monotonic()-start;result["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
  result["original552_status_unchanged"]="FAILED";write("RESULT.json",jb(result));write("OUTPUT_MANIFEST.json",jb(list(records)));print(json.dumps(result,sort_keys=True))
 return 0 if result["status"]=="METADATA_PROBE_COMPLETE" else 1
if __name__=="__main__":raise SystemExit(main())

