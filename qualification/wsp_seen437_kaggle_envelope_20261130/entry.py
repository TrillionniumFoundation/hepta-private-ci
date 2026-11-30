"""One fresh scientific process; no network, entropy, or dependency installation."""
import time
START=time.monotonic()
import resource
resource.setrlimit(resource.RLIMIT_CPU,(110,115))
resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback
M=1<<20
def digest(raw):return hashlib.sha256(raw).hexdigest()
def rawjson(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def cpu():
    a,b=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime
def budget():
    if cpu()>110 or time.monotonic()-START>135:raise TimeoutError("seen437 whole entry110CPU135wall")
def save(path,value):
    raw=rawjson(value)
    if len(raw)>M:raise ValueError("entry receipt cap")
    with path.open("xb")as f:f.write(raw);f.flush();os.fsync(f.fileno())
    d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(d)
    finally:os.close(d)
def checked(path,expected,cap=2*M):
    if path.is_symlink()or not path.is_file():raise ValueError("source/input regular file")
    raw=path.read_bytes()
    if len(raw)>cap or dict(bytes=len(raw),sha256=digest(raw))!=expected:raise ValueError("whole file identity: "+path.name)
    return raw
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);obj=importlib.util.module_from_spec(spec)
    sys.modules[name]=obj;spec.loader.exec_module(obj);return obj

def execute(config_path,capsule_root,work_root):
    root=Path(capsule_root).resolve();work_root=Path(work_root).resolve()
    cfg=json.loads(Path(config_path).read_bytes());ledger={}
    result=dict(schema="hepta-seen437-entry-v1",status="STARTED",request_id=cfg["request_id"],
        mode=cfg["mode"],numeric_work=ledger,diagnostic_complete=False,old_cache_parity=None,
        new_worlds=0,entropy_draws=0,numeric_recheck_complete=False,provider_authentication=False)
    try:
        profile=json.loads(checked(root/"envelope/EXECUTION_PROFILE.json",cfg["execution_profile"]))
        actual=cfg["mode"]=="SEEN437_ORIGINAL"
        if (not actual and cfg["mode"]!="MANUFACTURED_CONTROL")or profile["status"]!=("FROZEN_FOR_ONE_SEEN437_KAGGLE_PREFLIGHT" if actual else "MANUFACTURED_CONTROL"):
            raise ValueError("explicit frozen science or manufactured-control scope")
        for name,pin in cfg["capsule_files"].items():budget();checked(root/name,pin)
        if any(name=="numpy"or name.startswith("numpy.")for name in sys.modules):raise ValueError("NumPy imported before source admission")
        if not sys.dont_write_bytecode or len(os.sched_getaffinity(0))!=1:raise ValueError("fresh -B and single CPU")
        if any(os.environ.get(k)!="1"for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")):
            raise ValueError("threadpool limits precede numerical imports")
        numeric=module("seen_numeric",root/"envelope/numeric.py")
        ndir=work_root/"numeric";ndir.mkdir(mode=0o700)
        compilation=numeric.compile_reader(root/"envelope/mxcsr_reader.c",
            cfg["capsule_files"]["envelope/mxcsr_reader.c"]["sha256"],ndir/"mxcsr.so",ledger,budget)
        capsule,check=numeric.observe(ndir/"mxcsr.so",compilation["binary"],ledger)
        result["numeric_capsule"]=capsule;save(work_root/"NUMERIC_ADMISSION.json",capsule);budget()
        science=work_root/"output";science.mkdir(mode=0o700)
        mod=module("seen_run",root/"science/seen_run.py")
        scientific_config=dict(capacity_archive=str(root/"input/capacity.zip"),cohort_archive=str(root/"input/cohort.zip"),
            source_root=str(root/"science"),protocol_sha256=cfg["scientific_protocol"]["sha256"])
        result["scientific_result"]=mod.run(scientific_config,science,budget,capsule)
        budget()
        final,_=numeric.observe(ndir/"mxcsr.so",compilation["binary"],ledger)
        result["numeric_recheck_complete"]=numeric.same(capsule,final)
        result["final_numeric_capsule"]=final
        if not result["numeric_recheck_complete"]:raise ValueError("new numerical profile changed during fixed diagnostic")
        if result["scientific_result"].get("status")!="COMPLETE":raise ValueError("scientific diagnostic incomplete")
        result["old_cache_parity"]=result["scientific_result"].get("old_cached_parity")
        result["diagnostic_complete"]=True;result["status"]="COMPLETE"
    except BaseException:
        result["status"]="FAILED";result["error"]=traceback.format_exc()[-8192:]
    result["entry_waited_cpu_prefix_seconds"]=cpu()
    result["entry_wall_before_receipt_seconds"]=time.monotonic()-START
    if result["entry_waited_cpu_prefix_seconds"]>110 or result["entry_wall_before_receipt_seconds"]>135:
        result["status"]="FAILED";result["diagnostic_complete"]=False;result["budget_exceeded"]=True
    result["unmeasured_tail"]="ENTRY_RESULT fsync and interpreter exit; original group wait4 includes these costs"
    save(work_root/"ENTRY_RESULT.json",result)
    return result

if __name__=="__main__":
    r=execute(*sys.argv[1:4])
    raise SystemExit(0 if r["status"]=="COMPLETE"else 1)
