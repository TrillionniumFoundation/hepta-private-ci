"""Launch one frozen scientific child with a separate hard 300-second deadline.

The host job has a 330-second outer deadline. This wrapper changes neither the
frozen scientific source nor its inputs. It does not retry a scientific child.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time


THREAD_KEYS = (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS",
)


def limits():
    row = next(x for x in Path("/proc/self/cgroup").read_text().splitlines()
               if x.startswith("0::"))
    group = Path("/sys/fs/cgroup") / row.split("::", 1)[1].lstrip("/")
    result = {name: (group / name).read_text().strip()
              for name in ("memory.max", "cpu.max")}
    if result != {"memory.max": "2147483648", "cpu.max": "100000 100000"}:
        raise RuntimeError("Actual cgroup differs from the registered limits")
    return result


CHILD = r'''
import json,os,platform,resource,runpy,sys,time
from pathlib import Path
c=json.loads(sys.argv[1]);script=Path(c["root"])/c["script"]
row=next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
group=Path("/sys/fs/cgroup")/row.split("::",1)[1].lstrip("/")
limits={k:(group/k).read_text().strip() for k in ("memory.max","cpu.max")}
if limits!={"memory.max":"2147483648","cpu.max":"100000 100000"}:raise RuntimeError("Child resource mismatch")
r={"schema":"hepta-scientific-child-resource.v1","freeze_commit":c["freeze_commit"],"python":platform.python_version(),"executable":sys.executable,"pid":os.getpid(),"parent_pid":os.getppid(),"resource_limits":limits,"native_threads_before":len(list(Path("/proc/self/task").iterdir())),"thread_environment":{k:os.environ.get(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS")},"completed":False}
p=Path(c["root"])/"SCIENTIFIC_PROCESS_RESOURCES.json"
with p.open("x") as f:json.dump(r,f,indent=2)
sys.path.insert(0,str(script.parent));sys.argv=[str(script),*c["args"]]
start=time.monotonic()
try:
 runpy.run_path(str(script),run_name="__main__")
finally:
 r.update(completed=True,child_wall_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,native_threads_after=len(list(Path("/proc/self/task").iterdir())))
 temporary=p.with_suffix(".json.tmp")
 temporary.write_text(json.dumps(r,indent=2)+"\n");os.replace(temporary,p)
'''


def main():
    config = json.loads(sys.argv[1])
    root = Path(config["root"])
    freeze = config["freeze_commit"]
    if len(freeze) != 40 or any(x not in "0123456789abcdef" for x in freeze):
        raise ValueError("A full fixed commit is required")
    script = Path(config["script"])
    if not root.is_absolute() or script.is_absolute() or ".." in script.parts:
        raise ValueError("Use an absolute isolated root and relative script")
    prep = root / "SOURCE_PREPARATION_RECEIPT.json"
    prepared = json.loads(prep.read_bytes())
    if prepared["status"] != "ready" or prepared["freeze_commit"] != freeze:
        raise ValueError("The original source preparation is not ready")
    for name, identity in prepared["files"].items():
        raw = (root / name).read_bytes()
        if len(raw) != identity["bytes"] or hashlib.sha256(raw).hexdigest() != identity["sha256"]:
            raise ValueError("Prepared bytes changed: " + name)
    if str(script) not in prepared["files"]:
        raise ValueError("Scientific script was not included in the fixed preparation")
    record = {
        "schema": "hepta-bounded-scientific-launcher.v1",
        "freeze_commit": freeze,
        "source_preparation_receipt_sha256": hashlib.sha256(prep.read_bytes()).hexdigest(),
        "scientific_timeout_seconds": 300,
        "outer_job_timeout_seconds": 330,
        "external_startup_and_collection_allowance_seconds": 30,
        "timeout_scope": "one complete scientific child, including imports and source checks",
        "resource_limits": limits(),
        "launcher_python": platform.python_version(),
        "launcher_native_threads_before": len(list(Path("/proc/self/task").iterdir())),
        "thread_environment": {k: os.environ.get(k) for k in THREAD_KEYS},
        "scientific_argv": [str(root / script), *config["args"]],
        "scientific_retry_count": 0,
        "completed": False,
        "scientific_timed_out": False,
    }
    receipt = root / "EXECUTION_RESOURCES.json"
    with receipt.open("x") as stream:
        json.dump(record, stream, indent=2)
    stdout_path, stderr_path = root / "SCIENTIFIC_STDOUT.log", root / "SCIENTIFIC_STDERR.log"
    process, start = None, time.monotonic()
    try:
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            scientific_started = time.monotonic()
            scientific_deadline = scientific_started + 300
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", CHILD, json.dumps(config)],
                cwd=root, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                start_new_session=True,
            )
            record["scientific_pid"] = process.pid
            try:
                process.wait(timeout=max(0, scientific_deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                record["scientific_timed_out"] = True
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            record["scientific_returncode"] = process.returncode
            record["scientific_wait_wall_seconds"] = time.monotonic() - scientific_started
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
        record.update(completed=True, launcher_wall_seconds=time.monotonic() - start,
                      launcher_native_threads_after=len(list(Path("/proc/self/task").iterdir())))
        for label, path in (("stdout", stdout_path), ("stderr", stderr_path)):
            if path.exists():
                raw = path.read_bytes()
                record[label] = {"file": path.name, "bytes": len(raw),
                                 "sha256": hashlib.sha256(raw).hexdigest()}
        temporary = receipt.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(record, indent=2) + "\n")
        os.replace(temporary, receipt)
    sys.stdout.buffer.write(stdout_path.read_bytes())
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(stderr_path.read_bytes())
    sys.stderr.buffer.flush()
    print(json.dumps({"bounded_launcher": record}, sort_keys=True))
    if record["scientific_timed_out"]:
        return 124
    return 0 if record["scientific_returncode"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
