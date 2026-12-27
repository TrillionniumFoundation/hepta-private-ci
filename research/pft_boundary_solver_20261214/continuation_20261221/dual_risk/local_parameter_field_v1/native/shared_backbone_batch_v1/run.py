"""Fixed bounded supervisor; source admission precedes one scientific child."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback


def identity(path):
    digest=hashlib.sha256()
    size=0
    with Path(path).open("rb") as source:
        for block in iter(lambda:source.read(1048576),b""):
            size+=len(block)
            digest.update(block)
    return {"bytes":size,"sha256":digest.hexdigest()}


def atomic_json(path,value):
    temporary=path.with_name(path.name+".tmp")
    with temporary.open("w") as output:
        json.dump(value,output,indent=2,sort_keys=True,allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary,path)


def resource_contract(memory_cap):
    rows=Path("/proc/self/cgroup").read_text().splitlines()
    group=next((r.split(":",2)[2] for r in rows if r.startswith("0::")),None)
    if group is None or ".." in Path(group).parts:
        raise RuntimeError("bounded cgroup-v2 resource contract not visible")
    base=Path("/sys/fs/cgroup")
    current=base/group.lstrip("/")
    memory=(current/"memory.max").read_text().strip()
    cpu=(current/"cpu.max").read_text().strip()
    if memory=="max" or not 0<int(memory)<=memory_cap:
        raise RuntimeError("current job MemoryMax must enforce at most 1 GiB")
    quota,period=cpu.split()
    if quota=="max" or int(quota)>2*int(period):
        raise RuntimeError("current job CPUQuota must enforce at most 200 percent")
    return {"memory_max_bytes":int(memory),"cpu_quota":int(quota),
            "cpu_period":int(period),"affinity_cpu_count":len(os.sched_getaffinity(0)),
            "loadavg":list(os.getloadavg())}


def main():
    parser=argparse.ArgumentParser()
    for name in ("study-dir","model-path","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--frozen-commit",required=True)
    parser.add_argument("--expected-source-manifest-sha256",required=True)
    args=parser.parse_args()
    started=time.monotonic()
    own=Path(__file__).resolve().parent
    out=args.output
    out.mkdir(parents=True,exist_ok=False)
    report={"schema":"pft.shared-backbone-batch.supervisor.v1","completed":False,
        "all_checks_passed":False,"child_launches":0,"automatic_retries":0,
        "timed_out":False,"frozen_commit":args.frozen_commit}
    child=None
    try:
        if not re.fullmatch("[0-9a-f]{40}",args.frozen_commit):
            raise ValueError("published freeze commit required")
        if identity(own/"SOURCE_MANIFEST.json")["sha256"]!=args.expected_source_manifest_sha256:
            raise ValueError("source manifest differs from frozen identity")
        manifest=json.loads((own/"SOURCE_MANIFEST.json").read_text())
        if any(identity(own/n)!=x for n,x in manifest["files"].items()):
            raise ValueError("published source bytes differ")
        protocol=json.loads((own/"PROTOCOL.json").read_text())
        report["source_manifest"]=identity(own/"SOURCE_MANIFEST.json")
        report["source_files"]=manifest["files"]
        report["resource_enforcement"]=resource_contract(protocol["limits"]["memory_max_bytes"])
        report["free_bytes_before"]=shutil.disk_usage(out).free
        if report["free_bytes_before"]<256*1024*1024:
            raise RuntimeError("at least 256 MiB free storage required")
        if sys.getprofile() is not None or sys.gettrace() is not None:
            raise RuntimeError("no Python profiler or tracer permitted")
        environment=os.environ.copy()
        environment.update(protocol["thread_environment"])
        command=[sys.executable,"-B",str(own/"worker.py"),
            "--study-dir",str(args.study_dir),"--model-path",str(args.model_path),
            "--output",str(out),"--absolute-deadline",
            str(started+protocol["limits"]["soft_seconds_from_supervisor_start"]),
            "--frozen-commit",args.frozen_commit,
            "--expected-source-manifest-sha256",args.expected_source_manifest_sha256]
        with (out/"STDOUT.txt").open("xb") as stdout,(out/"STDERR.txt").open("xb") as stderr:
            report["child_launches"]=1
            child=subprocess.Popen(command,env=environment,stdout=stdout,stderr=stderr,
                                   start_new_session=True)
            timeout=max(0.001,protocol["limits"]["child_wall_seconds"]-(time.monotonic()-started))
            try:
                report["child_exit_code"]=child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                report["timed_out"]=True
                os.killpg(child.pid,signal.SIGKILL)
                report["child_exit_code"]=child.wait()
        worker_path=out/"WORKER_RESULTS.json"
        if worker_path.exists():
            report["worker_result_identity"]=identity(worker_path)
            try:
                worker=json.loads(worker_path.read_text())
                report["worker_summary"]={k:worker.get(k) for k in
                    ("completed","all_checks_passed","all_numerical_gates_passed",
                     "model_loads","model_counts","worker_timing","maximum_rss_kib")}
                report["completed"]=bool(worker.get("completed"))
                report["all_checks_passed"]=bool(worker.get("all_checks_passed")
                    and report["child_exit_code"]==0 and not report["timed_out"])
            except Exception as error:
                report["worker_parse_error"]=type(error).__name__+": "+str(error)
        else:
            report["worker_result_missing"]=True
    except BaseException as error:
        raw=traceback.format_exc()
        (out/"FAILURE.private.txt").write_text(raw)
        for old,new in ((str(args.study_dir),"<study>"),(str(args.model_path),"<model>"),
                        (str(out),"<output>"),(str(own),"<source>")):
            raw=raw.replace(old,new)
        (out/"FAILURE.txt").write_text(raw)
        report["failure"]={"type":type(error).__name__,"message":raw.splitlines()[-1]}
    finally:
        if child is not None and child.poll() is None:
            os.killpg(child.pid,signal.SIGKILL)
            report["child_exit_code"]=child.wait()
            report["forced_finalization_stop"]=True
        report["wall_seconds"]=time.monotonic()-started
        report["retained_files"]={p.relative_to(out).as_posix():identity(p)
            for p in sorted(out.rglob("*")) if p.is_file()}
        atomic_json(out/"RESULTS.json",report)
    print(json.dumps({k:report.get(k) for k in
        ("completed","all_checks_passed","child_launches","timed_out","wall_seconds")}))
    return 0 if report["all_checks_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
