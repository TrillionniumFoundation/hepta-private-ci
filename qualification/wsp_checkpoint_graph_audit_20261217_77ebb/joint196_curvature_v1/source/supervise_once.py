#!/usr/bin/env python3
"""External 300 second scientific process-group supervisor; no retries."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
             "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True)
    ap.add_argument("--protocol-sha256",required=True)
    a=ap.parse_args()
    root=Path(a.root).resolve()
    protocol=(root/"PROTOCOL_FROZEN.json").read_bytes()
    if hashlib.sha256(protocol).hexdigest()!=a.protocol_sha256:
        raise ValueError("protocol hash mismatch before any launch")
    obj=json.loads(protocol)
    if str(root)!=obj["fixed_root"] or obj["limits"]["scientific_hard_wall_seconds"]!=300:
        raise ValueError("wrong frozen root/budget")
    claim=root/"SUPERVISOR_CLAIM.json"
    with claim.open("x") as f:
        json.dump({"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "protocol_sha256":a.protocol_sha256,
                   "launches_allowed":1,"new_seeds":0},f,sort_keys=True)
        f.flush();os.fsync(f.fileno())
    if os.statvfs(root).f_bavail*os.statvfs(root).f_frsize<256*1024*1024:
        raise ValueError("insufficient free-disk reserve; launch refused")
    env=os.environ.copy()
    env.update({k:"1" for k in THREAD_KEYS})
    env["PYTHONDONTWRITEBYTECODE"]="1"
    t=time.monotonic()
    status="completed"
    with (root/"SCIENTIFIC.stdout").open("xb") as so,(root/"SCIENTIFIC.stderr").open("xb") as se:
        proc=subprocess.Popen([sys.executable,str(root/"source/run_design_once.py"),
            "--root",str(root),"--protocol-sha256",a.protocol_sha256],
            stdout=so,stderr=se,env=env,start_new_session=True)
        try:
            rc=proc.wait(timeout=300)
        except subprocess.TimeoutExpired:
            status="hard_timeout"
            os.killpg(proc.pid,signal.SIGKILL)
            rc=proc.wait()
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    result={"status":status,"returncode":rc,
            "scientific_wall_seconds":time.monotonic()-t,
            "children_user_seconds":usage.ru_utime,"children_system_seconds":usage.ru_stime,
            "maxrss_platform_units":usage.ru_maxrss,
            "hard_wall_seconds":300,"process_group_killed_on_timeout":True,
            "solver_internal_hard_wall_seconds":180,
            "new_seed_draws":0,"test_worlds_read":0,
            "protocol_sha256":a.protocol_sha256,
            "completion_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "timeout_semantics":"partial evidence only; no replay, restart, extra solver or retry"}
    with (root/"SUPERVISOR_RESULT.json").open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2)
        f.write("\n");f.flush();os.fsync(f.fileno())
    print(json.dumps(result,sort_keys=True),flush=True)

if __name__=="__main__":
    main()
