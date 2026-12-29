"""Frozen ROG executable/NumPy admission and actual resource readback."""
import hashlib
import importlib
import os
from pathlib import Path
import platform
import resource
import sys
from walsh_io import record,read_bound

def apply_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(115,120))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
    return {"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
       "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
       "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
       "cooperative_seconds":115,"parent_wait_seconds":120,
       "threads":{name:os.environ.get(name) for name in
          ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}}

def preflight(lock):
    if (platform.python_implementation()!=lock["implementation"] or
        platform.python_version()!=lock["version"] or sys.byteorder!=lock["byteorder"] or
        platform.system()!=lock["system"] or platform.machine()!=lock["machine"]):
        raise ValueError("Frozen interpreter/host identity")
    if Path(sys.executable).resolve()!=Path(lock["python"]["path"]).resolve():
        raise ValueError("Actual executable")
    paths=[lock["python"],*lock["dependency_files"].values()]
    admitted={}
    for row in paths:
        got=record(row["path"],cap=64<<20)
        if got!={k:row[k] for k in ("bytes","sha256")}:
            raise ValueError("Frozen dependency differs: "+row["path"])
        admitted[row["path"]]=got
    if any(os.environ.get(k)!="1" for k in
       ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")):
        raise ValueError("One-thread scientific profile")
    return admitted

def numpy_import(lock):
    sys.path.insert(0,str(Path(lock["numpy_origin"]).parent.parent))
    np=importlib.import_module("numpy")
    loader=type(np.__spec__.loader).__module__+"."+type(np.__spec__.loader).__name__
    if np.__version__!=lock["numpy_version"] or str(Path(np.__file__).resolve())!=lock["numpy_origin"] or loader!=lock["numpy_loader"]:
        raise ValueError("Actual NumPy identity")
    return np

def loaded():
    paths=set()
    for module in list(sys.modules.values()):
        path=getattr(module,"__file__",None)
        if isinstance(path,str) and path.startswith("/") and Path(path).is_file():
            paths.add(str(Path(path).resolve()))
    maps=Path("/proc/self/maps").read_text()
    for line in maps.splitlines():
        parts=line.split()
        if len(parts)>=6 and parts[-1].startswith("/") and Path(parts[-1]).is_file():
            paths.add(str(Path(parts[-1]).resolve()))
    if len(paths)>1024:raise ValueError("Bounded actual loaded-file inventory")
    return {"files":{p:record(p,cap=128<<20) for p in sorted(paths)},
            "proc_maps":maps,"python":sys.version,"executable":sys.executable,
            "no_complete_OS_prehash_claim":True}
