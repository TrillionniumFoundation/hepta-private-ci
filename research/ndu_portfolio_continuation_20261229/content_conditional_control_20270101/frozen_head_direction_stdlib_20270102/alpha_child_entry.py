"""Resource shim for a new read-only integer algebra entry; no model code."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import sys


def record(path, value):
    raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config",required=True)
    p.add_argument("--config-sha256",required=True)
    a = p.parse_args()
    raw = Path(a.config).read_bytes()
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=a.config_sha256:
        raise ValueError("exact bounded child invocation")
    c = json.loads(raw)
    if c["schema"]!="hepta.local-readonly-algebra-child.v1":
        raise ValueError("child schema")
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","TBB_NUM_THREADS"):
        if os.environ.get(name)!="1":
            raise ValueError("one-thread launch environment")
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="-1":
        raise ValueError("CPU visibility before scientific import")
    status = dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    if os.getuid()==0 or os.geteuid()==0 or int(status["CapEff"].strip(),16)!=0:
        raise ValueError("unprivileged no-capability NPROC enforcement")
    if sorted(os.sched_getaffinity(0))!=[c["cpu"]]:
        raise ValueError("one inherited CPU")
    inherited_data_limit = list(resource.getrlimit(resource.RLIMIT_DATA))
    resource.setrlimit(resource.RLIMIT_AS,(16*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_DATA,(1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_NPROC,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(180,185))
    libc = ctypes.CDLL(None,use_errno=True)
    if libc.prctl(38,1,0,0,0)!=0:
        raise OSError(ctypes.get_errno(),"PR_SET_NO_NEW_PRIVS")
    if len(list(Path("/proc/self/task").iterdir()))!=1:
        raise ValueError("single child thread before science")
    record(c["resource_receipt"],dict(schema="hepta.local-readonly-algebra-child-resources.v1",
        pid=os.getpid(),parent_pid=os.getppid(),python=sys.version,
        affinity=sorted(os.sched_getaffinity(0)),
        as_bytes=list(resource.getrlimit(resource.RLIMIT_AS)),
        data_bytes=list(resource.getrlimit(resource.RLIMIT_DATA)),
        inherited_data_bytes=inherited_data_limit,
        nproc=list(resource.getrlimit(resource.RLIMIT_NPROC)),
        fsize_bytes=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        cpu_seconds=list(resource.getrlimit(resource.RLIMIT_CPU)),
        real_uid=os.getuid(),effective_uid=os.geteuid(),effective_capabilities=status["CapEff"].strip(),
        no_new_privileges=True,threads_before_science=1,
        data_limit_is_not_an_rss_limit=True,cgroup_memory_hard_limit_claimed=False,
        scientific_source_modified=False,scientific_alarm_seconds=180))
    signal.signal(signal.SIGALRM,signal.SIG_DFL)
    signal.alarm(180)
    entry = Path(c["entry"])
    sys.path.insert(0,str(entry.parent))
    sys.argv = [str(entry)]+c["scientific_args"]
    try:
        runpy.run_path(str(entry),run_name="__main__")
    finally:
        signal.alarm(0)
        record(c["resource_after_receipt"],dict(schema="hepta.local-readonly-algebra-child-resource-exit.v1",
            threads_at_exit=len(list(Path("/proc/self/task").iterdir())),
            real_uid=os.getuid(),effective_uid=os.geteuid(),
            affinity=sorted(os.sched_getaffinity(0)),
            as_bytes=list(resource.getrlimit(resource.RLIMIT_AS)),
            data_bytes=list(resource.getrlimit(resource.RLIMIT_DATA)),
            nproc=list(resource.getrlimit(resource.RLIMIT_NPROC)),
            maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))


if __name__=="__main__":
    main()
