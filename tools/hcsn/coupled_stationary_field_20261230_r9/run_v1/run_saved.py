"""Run one pinned saved-data arithmetic program with local resource limits."""
import argparse
from datetime import datetime, timezone
import contextlib
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback
import uuid

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config",required=True)
    a=p.parse_args()
    config_path=Path(a.config).resolve()
    config=json.loads(config_path.read_bytes())
    container=Path(config["receipt_directory"]).resolve()
    if container.exists():
        raise ValueError("Receipt directory already exists; no resubmission")
    container.mkdir(parents=True)
    before=time.perf_counter()
    receipt={"schema":"hepta.hcsn.saved-arithmetic-run.v1","execution_id":str(uuid.uuid4()),
        "utc":datetime.now(timezone.utc).isoformat(),"kind":config["kind"],
        "source_commit":config["source_commit"],"config_sha256":digest(config_path),
        "runner_sha256":digest(__file__),"execution_attempts":0,
        "new_financial_evaluations":0,"new_ode_solves":0,
        "new_network_forward_iterations":0,"provider":"local_saved_data_arithmetic",
        "adopted_by_runtime":False,"python":sys.version}
    status=1
    try:
        for path,expected in config["input_source_pins"].items():
            if digest(path)!=expected:
                raise ValueError("Source or input pin differs: "+path)
        cpu=min(os.sched_getaffinity(0))
        os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(20,25))
        resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024*1024,16*1024*1024))
        receipt["resource_limits"]={"single_process":True,
            "cpu_affinity":sorted(os.sched_getaffinity(0)),
            "rlimit_as_bytes":list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu_seconds":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_fsize_bytes":list(resource.getrlimit(resource.RLIMIT_FSIZE))}
        receipt["execution_attempts"]=1
        (container/"START.json").write_text(json.dumps(receipt,indent=2)+"\n")
        sys.argv=[config["script"]]+config["arguments"]
        with (container/"STDOUT.txt").open("w") as out, (container/"STDERR.txt").open("w") as err:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    runpy.run_path(config["script"],run_name="__main__")
                    status=0
                except SystemExit as e:
                    status=e.code if isinstance(e.code,int) else (0 if e.code is None else 1)
        receipt["exit_code"]=status
        receipt["source_inputs_unchanged"]=all(digest(path)==expected
            for path,expected in config["input_source_pins"].items())
        result_path=Path(config["output_directory"])/"RESULTS.json"
        if result_path.exists():
            result=json.loads(result_path.read_bytes())
            receipt.update(result_execution_id=result.get("execution_id"),
                result_accepted=result.get("accepted"),result_sha256=digest(result_path))
        if not receipt["source_inputs_unchanged"]:
            status=1
    except BaseException as e:
        receipt["failure"]={"type":type(e).__name__,"message":str(e),
            "traceback":traceback.format_exc()}
        status=1
    receipt["runner_final_exit_code"]=status
    receipt["elapsed_seconds"]=time.perf_counter()-before
    usage=resource.getrusage(resource.RUSAGE_SELF)
    receipt["rusage"]={"user_cpu_seconds":usage.ru_utime,
        "system_cpu_seconds":usage.ru_stime,"maximum_rss_bytes":usage.ru_maxrss*1024}
    receipt["files"]=[]
    roots=[container,Path(config["output_directory"])]
    for root in roots:
        if root.exists():
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    receipt["files"].append({"path":str(path.relative_to(root)),
                        "root":"receipt" if root==container else "output",
                        "bytes":path.stat().st_size,"sha256":digest(path)})
    (container/"EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,ensure_ascii=False))
    return status

if __name__=="__main__":
    raise SystemExit(main())
