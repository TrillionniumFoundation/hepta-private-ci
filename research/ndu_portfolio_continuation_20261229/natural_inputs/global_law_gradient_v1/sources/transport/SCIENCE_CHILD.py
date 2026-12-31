"""One resource-checked scientific entry inside the qualified subreaper tree."""
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback

def write(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    if len(raw)>65536:raise ValueError("bounded child preflight")
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())

def main():
    began=time.monotonic();config=json.loads(Path(sys.argv[1]).read_bytes())
    if config["schema"]!="hepta.global-law-gradient-child-command.v1":
        raise ValueError("fixed child command")
    report=dict(schema="hepta.global-law-gradient-child-preflight.v1",passed=False,
        scientific_entry_attempts=0,model_or_native_called_by_wrapper=False)
    try:
        affinity=sorted(os.sched_getaffinity(0));limits=list(resource.getrlimit(resource.RLIMIT_AS))
        observed=None
        try:
            found=[x.split("::",1)[1] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::")]
            if len(found)==1:
                cgroup=Path("/sys/fs/cgroup")/found[0].lstrip("/")
                observed=dict(path=str(cgroup),memory_max=(cgroup/"memory.max").read_text().strip(),
                    cpu_max=(cgroup/"cpu.max").read_text().strip(),own_pid=os.getpid(),
                    own_pid_present=str(os.getpid()) in (cgroup/"cgroup.procs").read_text().split())
        except (OSError,ValueError) as error:
            observed=dict(error_type=type(error).__name__,error=str(error)[:512])
        report.update(affinity=affinity,address_space=limits,cgroup_observation=observed,
            aggregate_enforcement_not_inferred_from_request_or_AS=True)
        if len(affinity)!=1 or limits!=[17179869184]*2:
            raise RuntimeError("fixed actual single-CPU and per-process AS resources")
        argv=config["argv"]
        if not isinstance(argv,list) or not 1<=len(argv)<=32 or any(type(x) is not str or "\x00" in x for x in argv):
            raise ValueError("bounded frozen scientific argv")
        if sum(map(len,argv))>32768 or not Path(argv[0]).is_absolute():raise ValueError("absolute scientific entry")
        import torch
        report.update(torch=str(torch.__version__),torch_cuda=torch.version.cuda,
            torch_git=getattr(torch.version,"git_version",None),torch_build=torch.__config__.show())
        if str(torch.__version__)!="2.9.1+cpu" or torch.version.cuda is not None:
            raise RuntimeError("frozen Torch 2.9.1+cpu without CUDA required")
        report.update(passed=True,scientific_entry_attempts=1,
            preflight_host_seconds=time.monotonic()-began,thread_configuration_delegated_to_frozen_entry=True)
    except BaseException as error:
        report.update(error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:],preflight_host_seconds=time.monotonic()-began)
        write(config["receipt"],report)
        raise
    write(config["receipt"],report)
    sys.argv=list(argv)
    runpy.run_path(argv[0],run_name="__main__")

if __name__=="__main__":
    main()
