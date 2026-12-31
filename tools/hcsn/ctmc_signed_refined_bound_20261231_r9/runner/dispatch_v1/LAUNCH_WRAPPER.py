"""ROG R9 launch preflight; source and mathematical gates are in the frozen runner."""
import os,sys,json,signal
from pathlib import Path
record={"stage":"launcher_started","scientific_imports_before_exec":0}
try:
    before=signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
    after=signal.pthread_sigmask(signal.SIG_BLOCK,set())
    record["signal_mask_before"]=sorted(int(s) for s in before)
    record["signal_mask_after"]=sorted(int(s) for s in after)
    if signal.SIGALRM in after:
        raise RuntimeError("SIGALRM is still blocked before frozen wrapper")
    if 0 not in os.sched_getaffinity(0):
        raise RuntimeError("ROG CPU0 is unavailable")
    os.sched_setaffinity(0,{0})
    if os.sched_getaffinity(0)!={0}:
        raise RuntimeError("CPU0 affinity readback failed")
    record["affinity"]=sorted(os.sched_getaffinity(0))
    unified=[line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
             if line.startswith("0::")]
    if len(unified)!=1:
        raise RuntimeError("One unified cgroup identity required")
    cgroot=Path("/sys/fs/cgroup").resolve(strict=True)
    cgroup=(cgroot/unified[0].lstrip("/")).resolve(strict=True)
    if cgroup!=cgroot and cgroot not in cgroup.parents:
        raise RuntimeError("Cgroup path escapes kernel root")
    memory=(cgroup/"memory.max").read_text().strip()
    cpu=(cgroup/"cpu.max").read_text().strip()
    quota,period=cpu.split()
    record["cgroup"]={"path":str(cgroup),"memory.max":memory,"cpu.max":cpu}
    if memory!=str(1073741824):
        raise RuntimeError("Actual H cgroup MemoryMax is not 1GiB")
    if quota=="max" or int(quota)!=int(period) or int(period)<=0:
        raise RuntimeError("Actual H cgroup CPUQuota is not one CPU")
    command = ["/usr/bin/python3","-B","/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_signed_refined_r9_source_v1/runner/run_isolated.py","--provider","rog","--input","/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_uniform_r7r2_replica_v3/archive_v3/unpacked/science/RESULTS.json","--prior-signed-input","/home/qian-qi/work/hcsn-audit-3c210f35677b/hcsn-ctmc-signed-time-r8-20261231-v1/science/RESULTS.json","--runner-manifest-sha256","bca1b96a85458a9d9b768a1cee7c1bcd6d4a624865034870ed834ecf944f7d9c","--runner-commit","cab48b6ef1749ee593e1807c2b63ccbb4ba7ddc6"]
    record.update(stage="exec_frozen_wrapper",wrapper_argv=command)
    print(json.dumps(record,sort_keys=True),flush=True)
    os.execv(command[0],command)
except BaseException as error:
    record.update(stage="launcher_failed_before_exec",error=repr(error))
    print(json.dumps(record,sort_keys=True),flush=True)
    raise
