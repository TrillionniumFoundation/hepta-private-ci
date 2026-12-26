"""Bounded local entry. Hash checks precede NumPy/model imports and execution."""
from pathlib import Path
import datetime
import hashlib
import importlib.util
import json
import os
import resource
import signal
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
PROTOCOL=HERE/"PROTOCOL.json"
OUTPUT=HERE/"RESULT.json"


def main():
    if OUTPUT.exists():
        raise RuntimeError("result already exists; do not silently rerun qualification")
    protocol_raw=PROTOCOL.read_bytes()
    protocol=json.loads(protocol_raw)
    limits=protocol["resource_limits"]
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[key]="1"
    resource.setrlimit(resource.RLIMIT_CPU,(limits["cpu_soft_seconds"],limits["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS,(limits["address_space_bytes"],limits["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(limits["file_size_bytes"],limits["file_size_bytes"]))
    resource.setrlimit(resource.RLIMIT_NOFILE,(limits["open_files"],limits["open_files"]))
    allowed=os.sched_getaffinity(0)
    os.sched_setaffinity(0,{min(allowed)})
    def expired(_sig,_frame):
        raise TimeoutError("qualification wall alarm")
    signal.signal(signal.SIGALRM,expired)
    signal.setitimer(signal.ITIMER_REAL,limits["wall_alarm_seconds"])
    wall0=time.monotonic();cpu0=time.process_time()
    start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    exit_code=0
    pins_verified=False
    try:
        for name,pin in protocol["files"].items():
            raw=(HERE/name).read_bytes()
            if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
                raise ValueError("frozen source/input mismatch: "+name)
        pins_verified=True
        sys.path.insert(0,str(HERE))
        spec=importlib.util.spec_from_file_location("prefill_qualification",HERE/"qualify.py")
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result=module.run()
        import numpy
        result["runtime"]={"python":sys.version,"numpy":numpy.__version__,
                           "requested_threads":{k:os.environ[k] for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}}
        try:
            from threadpoolctl import threadpool_info
            result["runtime"]["observed_pools"]=threadpool_info()
            assert all(p["num_threads"]==1 for p in result["runtime"]["observed_pools"])
        except ImportError:
            result["runtime"]["observed_pools"]=None
    except BaseException as error:
        result={"schema":"hepta.looped-prefill-functional-results.v1","status":"FAIL",
                "error_type":type(error).__name__,"error":str(error),"traceback":traceback.format_exc()}
        exit_code=1
    usage=resource.getrusage(resource.RUSAGE_SELF)
    result["receipt"]={"protocol_sha256":hashlib.sha256(protocol_raw).hexdigest(),"started_at_utc":start,
                       "finished_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       "wall_seconds":time.monotonic()-wall0,"cpu_seconds":time.process_time()-cpu0,
                       "user_seconds":usage.ru_utime,"system_seconds":usage.ru_stime,
                       "max_rss_kib_linux":usage.ru_maxrss,"cpu_affinity":sorted(os.sched_getaffinity(0)),
                       "resource_limits":limits,"exit_code":exit_code,
                       "source_pins_verified_before_numpy_import":pins_verified}
    with OUTPUT.open("x") as stream:
        json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"status":result["status"],"output":OUTPUT.name,"receipt":result["receipt"]},sort_keys=True),flush=True)
    signal.setitimer(signal.ITIMER_REAL,0)
    return exit_code


if __name__=="__main__":
    raise SystemExit(main())
