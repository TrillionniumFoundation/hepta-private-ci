import hashlib,json,os,sys,types
from pathlib import Path
ROOT=Path("/home/qian-qi/wsp-r22-t6-common-bias-ef7f2d66edc9-v1/source")
def need(ok,message):
    if not ok:raise RuntimeError(message)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def bound(path,want,cap=1048576):
    b=path.read_bytes()
    need(len(b)<=cap and pin(b)==want,"source/library identity:"+str(path))
    return b
lockraw=(ROOT/"SOURCE_LOCK.json").read_bytes()
need(hashlib.sha256(lockraw).hexdigest()=="69b586a5b2338c3aba503aaa88cfe79a1b2f4faf5dca1b6b717366690458fd6b","original source lock")
lock=json.loads(lockraw)
binding=json.loads(bound(ROOT/"vendor/RUNTIME_BINDING.json",lock["files"]["vendor/RUNTIME_BINDING.json"]))
expected_paths=[
"/home/qian-qi/wsp_global_root12_rog_20261215_5177_v1/stage_b_metadata_v2/support",
"/home/qian-qi/wsp28_native_margin_20261214_5177_v1/host_run_v1/deps"]
need(binding["dependency_paths"]==expected_paths
     and os.environ.get("PYTHONPATH")==":".join(expected_paths),"only the original bound dependency paths")
need(sys.version_info[:3]==(3,12,16)
     and Path(sys.executable).resolve()==Path(binding["python"]["path"]).resolve(),"original Python")
bound(Path(binding["python"]["path"]),{k:binding["python"][k] for k in ("bytes","sha256")},33554432)
support=binding["official_support"]
bound(Path(support["directory"])/"threadpoolctl.py",support["files"]["threadpoolctl.py"])
os.sched_setaffinity(0,{0})
for name in ("limits","common","numeric_profile"):
    need(name not in sys.modules,"fresh source module")
    raw=bound(ROOT/"vendor"/(name+".py"),lock["files"]["vendor/"+name+".py"])
    m=types.ModuleType(name);m.__file__=str(ROOT/"vendor"/(name+".py"));sys.modules[name]=m
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
import numpy as np
from threadpoolctl import threadpool_info
profile=sys.modules["numeric_profile"].numeric_profile(np,binding["numeric_profile"])
print(json.dumps({"status":"PASS_ORIGINAL_NUMERIC_PROFILE","protocol_scope":"dependency import/profile only",
"preflight_source_sha256":hashlib.sha256(sys.orig_argv[sys.orig_argv.index("-c")+1].encode()).hexdigest(),
"original_source_lock":pin(lockraw),"runtime_binding":lock["files"]["vendor/RUNTIME_BINDING.json"],
"original_bootstrap_mechanism":"sys.path.extend(binding['dependency_paths']) before runpy",
"this_explicit_PYTHONPATH":os.environ["PYTHONPATH"],"numpy_package_path":np.__file__,
"numpy_core_path":np._core._multiarray_umath.__file__,"BLAS_paths":[p["filepath"] for p in threadpool_info()],
"numeric_profile":profile,"scientific_input_reads":0,"model_calls":0,"gradient_or_QP_updates":0,
"candidate_writes":0,"production_writes":0},sort_keys=True),flush=True)
