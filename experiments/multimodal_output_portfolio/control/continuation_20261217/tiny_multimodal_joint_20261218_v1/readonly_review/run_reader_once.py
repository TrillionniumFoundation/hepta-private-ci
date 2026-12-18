"""One bounded local file-reader invocation; no science or provider invocation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ACTUAL = Path("/workspace/hepta-ndu-research/publication_queue/tiny_multimodal_actual_20261218_v1")
RUN = HERE / "reader_run_01"
START = time.monotonic()
DEADLINE = START + 20


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 262144:
        raise ValueError("bounded supervision record")
    with (RUN / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def absent(pid):
    try:
        os.killpg(pid, 0)
        return False
    except ProcessLookupError:
        return True


def child_setup():
    os.setsid()
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_FSIZE, (262144, 262144))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)
    save("child_limits_before_exec.json", {"pid": os.getpid(), "affinity": sorted(os.sched_getaffinity(0)),
         "nice": os.getpriority(os.PRIO_PROCESS, 0), "rlimits": {str(k): resource.getrlimit(k) for k in
         (resource.RLIMIT_CPU, resource.RLIMIT_AS, resource.RLIMIT_FSIZE, resource.RLIMIT_CORE)}})


os.umask(0o077)
RUN.mkdir(mode=0o700, exist_ok=False)
argv = [sys.executable, "-I", "-B", str(HERE / "verify_tiny_receipt.py"),
        "--source", str(ACTUAL / "source/tiny_multimodal_train.py"),
        "--bundle", str(ACTUAL / "received/tiny_multimodal_bundle.zip"),
        "--receipt", str(ACTUAL / "received/tiny_multimodal_receipt.json"),
        "--collect", str(ACTUAL / "received/owner/04_collect.stdout"),
        "--stdout", str(ACTUAL / "received/cloud_stdout.log"),
        "--stderr", str(ACTUAL / "received/cloud_stderr.log"),
        "--output-dir", str(RUN / "review")]
sources = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in
           ("tiny_media_readonly.py", "verify_tiny_receipt.py", "run_reader_once.py")}
save("command.json", {"argv": argv, "cwd": str(HERE), "python": sys.version,
                     "source_sha256_before": sources, "only_file_reader": True,
                     "science_rerun": False, "child_cpu_limit": [8, 9], "parent_wall_limit_seconds": 20})
record, proc = {"complete": False, "group_absent": False}, None
try:
    with (RUN / "stdout.original").open("xb", buffering=0) as out, (RUN / "stderr.original").open("xb", buffering=0) as err:
        proc = subprocess.Popen(argv, cwd=str(HERE), stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                preexec_fn=child_setup)
        try:
            proc.wait(timeout=max(0.001, DEADLINE - time.monotonic() - 2))
        except subprocess.TimeoutExpired:
            record["timeout"] = True
except BaseException as exc:
    record.update(error_type=type(exc).__name__, error=str(exc))
finally:
    if proc is not None:
        try:
            if not absent(proc.pid):
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=min(0.5, max(0.001, DEADLINE - time.monotonic())))
                except subprocess.TimeoutExpired:
                    pass
            if not absent(proc.pid):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=max(0.001, DEADLINE - time.monotonic()))
            record.update(exit_code=proc.returncode, leader_reaped=True, group_absent=absent(proc.pid))
        except BaseException as exc:
            record.update(cleanup_error=type(exc).__name__)
    record["source_sha256_after"] = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in sources}
    record["sources_unchanged"] = record["source_sha256_after"] == sources
    for label, who in (("parent", resource.RUSAGE_SELF), ("children_reaped", resource.RUSAGE_CHILDREN)):
        use = resource.getrusage(who)
        record[label] = {"user_seconds": use.ru_utime, "system_seconds": use.ru_stime,
                         "cpu_seconds": use.ru_utime + use.ru_stime, "maxrss_raw": use.ru_maxrss}
    record["elapsed_seconds_before_receipt"] = time.monotonic() - START
    record["complete"] = (record.get("exit_code") == 0 and record["group_absent"] and record["sources_unchanged"]
                          and not record.get("timeout") and record["elapsed_seconds_before_receipt"] < 20)
    save("reader_supervisor_receipt.json", record)
    print(json.dumps(record, sort_keys=True))
raise SystemExit(0 if record["complete"] else 2)
