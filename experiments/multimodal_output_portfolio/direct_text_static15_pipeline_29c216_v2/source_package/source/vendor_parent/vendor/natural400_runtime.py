"""Frozen existing CPU environment and actual bounded-process observations."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import resource
import sys

THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")
LIMITS={"RLIMIT_CPU":[1470,1500],"RLIMIT_AS":[3221225472,3221225472],
        "RLIMIT_FSIZE":[4294967296,4294967296],"RLIMIT_CORE":[0,0]}
MAX_FILE=64<<20
MAX_ENVIRONMENT=256<<20

def file_record(path):
    path=Path(path).resolve(strict=True)
    before=path.stat()
    if not path.is_file() or before.st_size>MAX_FILE:
        raise ValueError("Bounded regular dependency file required")
    h=sha256();count=0
    with path.open("rb") as stream:
        while block:=stream.read(1<<20):h.update(block);count+=len(block)
    after=path.stat()
    if (count!=before.st_size or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
            !=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)):
        raise ValueError("Dependency changed during observation")
    return {"path":str(path),"bytes":count,"sha256":h.hexdigest()}

def record_paths(paths):
    result={};total=0
    for path in sorted({str(Path(p).resolve(strict=True)) for p in paths}):
        row=file_record(path);total+=row["bytes"]
        if total>MAX_ENVIRONMENT:raise ValueError("Fixed environment observation byte cap")
        result[path]=row
    return result

def mapped_libraries():
    paths=[]
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts=line.split(maxsplit=5)
        if len(parts)==6 and parts[5].startswith("/") and ".so" in parts[5]:
            if parts[5].endswith(" (deleted)"):
                raise ValueError("A loaded native library was deleted")
            paths.append(parts[5])
    return record_paths(paths)

def numpy_modules():
    paths=[]
    for name,module in sorted(sys.modules.copy().items()):
        if name=="numpy" or name.startswith("numpy."):
            path=getattr(module,"__file__",None)
            if path is not None:paths.append(path)
    return record_paths(paths)

def process_observation():
    status={}
    for line in Path("/proc/self/status").read_text().splitlines():
        key,_,value=line.partition(":")
        if key in ("Threads","VmRSS","VmPeak"):status[key]=value.strip()
    model=None
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            model=line.partition(":")[2].strip();break
    return {"pid":os.getpid(),"cpu_count":os.cpu_count(),
        "affinity":sorted(os.sched_getaffinity(0)),
        "nice":os.getpriority(os.PRIO_PROCESS,0),"cpu_model":model,
        "process_status":status,"thread_environment":{k:os.environ.get(k) for k in THREADS}}

def bind_job():
    value=os.environ.get("HEPTA_RUNTIME_JOB_ID")
    if type(value) is not str or re.fullmatch("[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}",value) is None:
        raise ValueError("Original normal runtime job identity required")
    return value

def apply_limits():
    available=sorted(os.sched_getaffinity(0))
    if not available:raise ValueError("No allowed CPU")
    os.sched_setaffinity(0,{available[0]})
    for name,value in LIMITS.items():resource.setrlimit(getattr(resource,name),tuple(value))
    actual={name:list(resource.getrlimit(getattr(resource,name))) for name in LIMITS}
    if actual!=LIMITS or len(os.sched_getaffinity(0))!=1:
        raise ValueError("Actual fixed limits/affinity differ")
    return {"affinity_before":available,"affinity_after":sorted(os.sched_getaffinity(0)),
            "requested_limits":LIMITS,"actual_limits":actual}

def locked_files(lock):
    if (platform.python_version()!=lock["version"]
            or platform.python_implementation()!=lock["implementation"]
            or platform.system()!=lock["system"] or platform.machine()!=lock["machine"]
            or sys.byteorder!=lock["byteorder"] or file_record(sys.executable)!=lock["python"]):
        raise ValueError("Actual Python/platform identity differs")
    for row in lock["dependency_files"].values():
        if file_record(row["path"])!=row:raise ValueError("Frozen NumPy dependency differs")
    if any(os.environ.get(k)!="1" for k in THREADS):
        raise ValueError("All four thread environment values must be one")
    if os.environ.get("PYTHONDONTWRITEBYTECODE")!="1" or not sys.dont_write_bytecode:
        raise ValueError("No bytecode-write mode is required")
    if not sys.flags.isolated or sys.flags.no_site:
        raise ValueError("Scientific child requires -I -B and normal site, without -S")
    if os.getpriority(os.PRIO_PROCESS,0)!=15:raise ValueError("Actual nice must be 15")

def before(lock,np):
    locked_files(lock)
    if sys.modules.get("numpy") is not np:
        raise ValueError("The actual imported NumPy object is required")
    if np.__version__!=lock["numpy_version"] or str(Path(np.__file__).resolve())!=str(Path(lock["numpy_origin"]).resolve()):
        raise ValueError("Imported NumPy version/origin differs")
    loader=type(np.__spec__.loader).__module__+"."+type(np.__spec__.loader).__name__
    if loader!=lock["numpy_loader"]:raise ValueError("Imported NumPy loader differs")
    modules=numpy_modules()
    core={v["path"] for k,v in lock["dependency_files"].items() if "_multiarray_umath." in k}
    if not core or not core.issubset(modules):raise ValueError("Locked core is not actually loaded")
    return {"runtime_job_id":bind_job(),"python":file_record(sys.executable),
        "numpy_version":np.__version__,"numpy_origin":str(Path(np.__file__).resolve()),
        "numpy_module_files":modules,"mapped_native_libraries":mapped_libraries(),
        "process":process_observation()}

def after(lock,prior):
    locked_files(lock)
    if bind_job()!=prior["runtime_job_id"]:raise ValueError("Runtime job identity changed")
    for group in ("numpy_module_files","mapped_native_libraries"):
        for row in prior[group].values():
            if file_record(row["path"])!=row:
                raise ValueError("Previously loaded environment file changed")
    import numpy as np
    if np.__version__!=lock["numpy_version"]:raise ValueError("NumPy version changed")
    return {"runtime_job_id":bind_job(),"python":file_record(sys.executable),
        "numpy_version":np.__version__,"numpy_module_files":numpy_modules(),
        "mapped_native_libraries":mapped_libraries(),"process":process_observation(),
        "all_before_files_unchanged":True,
        "additional_late_imports_are_recorded_not_relabelled_as_initial":True}

def preflight(lock):
    """Raw observations before the corresponding admission comparisons."""
    return {"python":file_record(sys.executable),
        "version":platform.python_version(),"implementation":platform.python_implementation(),
        "system":platform.system(),"machine":platform.machine(),"byteorder":sys.byteorder,
        "dependency_files":{k:file_record(v["path"]) for k,v in lock["dependency_files"].items()},
        "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "isolated":sys.flags.isolated,"no_site":sys.flags.no_site,
        "dont_write_bytecode":sys.dont_write_bytecode,
        "bytecode_environment":os.environ.get("PYTHONDONTWRITEBYTECODE"),
        "numpy_preloaded":any(n=="numpy" or n.startswith("numpy.") for n in sys.modules),
        "process":process_observation()}
