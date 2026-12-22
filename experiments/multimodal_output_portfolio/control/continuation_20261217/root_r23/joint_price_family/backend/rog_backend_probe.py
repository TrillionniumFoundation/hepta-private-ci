"""Observe the previously qualified ROG Python under bounded CPU-only limits."""
import os,sys,time,json,resource,hashlib,importlib.metadata
start=time.monotonic()
expected="/home/qian-qi/HeptaRuntimeTasks/ndu-signed-kappa-lp-deps-v1/venv/bin/python"
if os.path.abspath(sys.executable)!=expected: raise RuntimeError("fixed existing Python path")
with open(os.path.realpath(sys.executable),"rb") as f: data=f.read(8014049)
if len(data)!=8014048 or hashlib.sha256(data).hexdigest()!="665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a": raise RuntimeError("existing Python identity changed")
del data
available=os.sched_getaffinity(0)
os.sched_setaffinity(0,{min(available)})
current_nice=os.getpriority(os.PRIO_PROCESS,0)
if current_nice<15: os.nice(15-current_nice)
for name,pair in {"CPU":(45,46),"AS":(1073741824,1073741824),"FSIZE":(4194304,4194304),"NOFILE":(64,64),"CORE":(0,0)}.items():
    resource.setrlimit(getattr(resource,"RLIMIT_"+name),pair)
result={"schema":"hepta.j1.rog-backend-observation.v1","probe_completed":False,"backend_ready":False,"python":sys.version.split()[0],"torch":None,"torch_package_version":None,"device":"cpu","executable":expected,"actual_limits":{k:list(resource.getrlimit(getattr(resource,"RLIMIT_"+k))) for k in ("CPU","AS","FSIZE","NOFILE","CORE")},"affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),"model_calls":0,"encoder_calls":0,"backward_calls":0,"optimizer_calls":0,"dependency_installations":0,"cloud_execution":False}
print(json.dumps({"schema":"hepta.j1.rog-backend-start.v1","python":result["python"],"limits":result["actual_limits"],"model_calls":0},sort_keys=True),flush=True)
try:
    result["torch_package_version"]=importlib.metadata.version("torch")
    import torch
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    x=torch.tensor([1.0,2.0],dtype=torch.float32,device="cpu")
    if not torch.equal(x+x,torch.tensor([2.0,4.0],dtype=torch.float32)): raise RuntimeError("CPU arithmetic")
    result.update(backend_ready=True,torch=torch.__version__,torch_threads=[torch.get_num_threads(),torch.get_num_interop_threads()],torch_config_sha256=hashlib.sha256(torch.__config__.show().encode()).hexdigest(),probe_scalar_elements=2)
except Exception as exc:
    result["backend_error"]={"type":type(exc).__name__,"message":str(exc)[:2048]}
result.update(probe_completed=True,actual_cpu_seconds=time.process_time(),actual_wall_seconds=time.monotonic()-start,peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
if result["actual_cpu_seconds"]>=38 or result["actual_wall_seconds"]>=48: raise RuntimeError("observation publication budget")
print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
