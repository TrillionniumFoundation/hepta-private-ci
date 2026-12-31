"""Read back actual limits and execute the unchanged frozen input restorer."""
import hashlib
import json
import os
from pathlib import Path
import signal
import time

BASE=Path.home()/"work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
SOURCE=BASE/"restore_observer_inputs_0e057496.py"
EXPECTED="0e05749602ca349e52301b009b7e39575198bbd2a96755af149ba2b271126175"
OUTPUT=BASE/"POCKET4_RESTORE_OUTER.json"
began=time.monotonic()
record={"schema":"hepta.hcsn.observer.input-restore-outer.v1","accepted":False,
        "source_sha256":EXPECTED,"restore_exec_attempted":False,"source_exit_code":None,
        "requested":{"memory_max_bytes":536870912,"cpu_quota_percent":100,"affinity":[1],
                     "inner_seconds":60,"outer_seconds":70},"failures":[]}
if OUTPUT.exists():raise FileExistsError("Unique input-restoration outer receipt already exists")
def save():
    OUTPUT.write_text(json.dumps(record,indent=2)+"\n")
def deadline(_sig,_frame):
    raise TimeoutError("Fixed 60 second restoration deadline")
try:
    raw=SOURCE.read_bytes()
    record["actual_source_sha256"]=hashlib.sha256(raw).hexdigest()
    if record["actual_source_sha256"]!=EXPECTED:raise ValueError("Frozen restoration source differs")
    lines=Path("/proc/self/cgroup").read_text().splitlines()
    unified=[line.split(":",2)[2] for line in lines if line.startswith("0::")]
    if len(unified)!=1:raise RuntimeError("Unified cgroup unavailable")
    cg=Path("/sys/fs/cgroup")/unified[0].lstrip("/")
    memory=(cg/"memory.max").read_text().strip()
    cpu=(cg/"cpu.max").read_text().split()
    record["actual"]={"memory_max":memory,"cpu_max":cpu,"affinity":sorted(os.sched_getaffinity(0))}
    if memory!="536870912" or len(cpu)!=2 or not all(x.isdigit() for x in cpu) or int(cpu[0])!=int(cpu[1]) or int(cpu[0])<=0 or record["actual"]["affinity"]!=[1]:
        raise RuntimeError("Actual cgroup/affinity differs from frozen restoration contract")
    signal.signal(signal.SIGALRM,deadline)
    signal.setitimer(signal.ITIMER_REAL,60)
    record["restore_exec_attempted"]=True;save()
    scope={"__name__":"__main__","__file__":str(SOURCE)}
    try:
        exec(compile(raw,str(SOURCE),"exec"),scope,scope)
        record["source_exit_code"]=0
    except SystemExit as exc:
        record["source_exit_code"]=exc.code if isinstance(exc.code,int) else 1
    record["source_sha256_after"]=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    record["accepted"]=record["source_exit_code"]==0 and record["source_sha256_after"]==EXPECTED
except BaseException as exc:
    record["failures"].append({"type":type(exc).__name__,"message":str(exc)})
finally:
    signal.setitimer(signal.ITIMER_REAL,0)
    record["elapsed_seconds"]=time.monotonic()-began
    if record["elapsed_seconds"]>=60:record["accepted"]=False
    save();print(json.dumps(record),flush=True)
raise SystemExit(0 if record["accepted"] else 1)
