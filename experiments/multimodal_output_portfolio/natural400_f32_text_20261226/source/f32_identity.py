"""Actual limits and recorded NumPy/BLAS environment; arithmetic semantics remain conditional."""
import json
import os
from pathlib import Path
import resource
import sys
from f32_contract import LIMITS
import natural400_runtime as rt

def limits():
    actual={name:list(resource.getrlimit(getattr(resource,name))) for name in LIMITS}
    if actual!=LIMITS or len(os.sched_getaffinity(0))!=1:
        raise ValueError("Actual fixed child limits and one-CPU affinity")
    for key in (*rt.THREADS,"VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
        if os.environ.get(key)!="1":raise ValueError("All six numerical thread environment values one")
    return {"requested":LIMITS,"actual":actual,"affinity":sorted(os.sched_getaffinity(0))}

def observation(np):
    # Config/dispatch metadata are recorded; they do not prove a reduction tree or FMA count.
    config=getattr(np.__config__,"CONFIG",None)
    core=sys.modules.get("numpy._core._multiarray_umath")
    features=getattr(core,"__cpu_features__",None)
    row={"numpy_config_repr":repr(config),
         "numpy_runtime_CPU_features_repr":repr(features),
         "operation":"np.matmul(F32[8,16],F32[16448,16].T), then np.add with F32 bias and explicit F32 out",
         "rounding_storage":"every produced storage word independently checked against integer RN-even",
         "accumulation_implementation":"observed actual point errors only; arbitrary BLAS arithmetic is not certified",
         "no_TF32_GPU_or_mixed_precision_request":True,
         "matmul_CPU_path":True,"saved_F64_features_are_inputs":True}
    if len(json.dumps(row).encode())>1<<20:raise ValueError("Bounded actual configuration observation")
    return row

def preflight(source):
    lock=json.loads((Path(source)/"ENVIRONMENT_LOCK.json").read_bytes())
    return lock,rt.preflight(lock)

def before(lock,np):
    return {**rt.before(lock,np),"precision_profile":observation(np)}

def after(lock,prior):
    return {**rt.after(lock,prior),"initial_precision_profile":prior["precision_profile"]}
