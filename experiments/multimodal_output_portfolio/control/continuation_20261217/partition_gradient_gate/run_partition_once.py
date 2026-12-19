"""Root-owned single bounded execution of the frozen partition training gate."""
import time
PARENT_IMPORT_CLOCK = time.monotonic()
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual_run_01"
PINS = {
    "train_partition_gate.py": "7a53aa07b5aa3e143400506bcb55cc7eaeebf8145ab2f66b89a38ff60db278b4",
    "PARTITION_GRADIENT_GATE_ZH.md": "3f33379545dbf8e88ad3847f3f16f040d28abdadadffa386c08e526dc7fc2c00",
    "PROTOCOL_AND_RUN_ZH.md": "684029f70a1feb9bd58a75f8d438a153ae1f6e7090bab954d0076ea1365aeb55",
    "PARTITION_GRADIENT_GATE_PEER_ZH.md": "bf169538e31114639d1a0220427e26c02ae7b46c06c8fa53c6ff4fe30160e35f",
}
CAP = 262144
WHOLE = 12.0

def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write_new(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return len(raw)

def group_is_absent(pid):
    try:
        os.killpg(pid, 0)
        return False
    except ProcessLookupError:
        return True
    except PermissionError:
        return None

def main():
    before = {name: digest(ROOT / name) for name in PINS}
    if any(before[name]["sha256"] != expected for name, expected in PINS.items()):
        raise ValueError("frozen source mismatch; candidate not started")
    OUT.mkdir(exist_ok=False)
    selected_cpu = min(os.sched_getaffinity(0))
    argv = [sys.executable, "-I", "-B", str(ROOT / "train_partition_gate.py"),
            "--out", str(OUT / "run_01"),
            "--expected-source-sha256", PINS["train_partition_gate.py"]]
    request = {
        "schema": "partition-gradient-gate-actual-invocation-v1",
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "argv": argv, "cwd": str(ROOT), "source_before": before,
        "parent_source": digest(Path(__file__)), "python": sys.version,
        "platform": platform.platform(), "machine": platform.machine(),
        "limits": {"cpu_soft_seconds": 8, "cpu_hard_seconds": 9,
                   "address_space_bytes": 134217728, "file_bytes": CAP,
                   "all_actual_invocation_output_bytes": CAP,
                   "parent_whole_seconds": WHOLE, "cleanup_wall_seconds": 2,
                   "cpu_affinity": [selected_cpu]},
        "clock_scope": "parent after import time through final receipt publication; includes child startup/import/hash/run; interpreter bootstrap before the clock is not measured by this clock",
        "scope": "four frozen PRNG rounds, 262144 paths, 524288 public randrange calls; one declared nonrandom negative count table; no model or old solver",
    }
    write_new(OUT / "REQUEST.json", request)

    def bound_child():
        os.sched_setaffinity(0, {selected_cpu})
        settings = ((resource.RLIMIT_CPU, (8, 9)),
                    (resource.RLIMIT_AS, (134217728, 134217728)),
                    (resource.RLIMIT_FSIZE, (CAP, CAP)),
                    (resource.RLIMIT_CORE, (0, 0)),
                    (resource.RLIMIT_NOFILE, (64, 64)))
        for kind, value in settings:
            resource.setrlimit(kind, value)
        write_new(OUT / "CHILD_ACTUAL_LIMITS.json", {
            "pid": os.getpid(), "process_group": os.getpgrp(),
            "session": os.getsid(0), "cpu_affinity": sorted(os.sched_getaffinity(0)),
            "actual_rlimits": {str(kind): list(resource.getrlimit(kind)) for kind, _ in settings}
        })

    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child = None
    exit_code = None
    timed_out = False
    error = None
    cleanup_error = None
    cleanup_seconds = 0.0
    try:
        remaining = WHOLE - (time.monotonic() - PARENT_IMPORT_CLOCK)
        if remaining <= 0:
            raise TimeoutError("parent preparation exhausted original deadline")
        with (OUT / "stdout.log").open("xb") as stdout, (OUT / "stderr.log").open("xb") as stderr:
            child = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr,
                                     preexec_fn=bound_child, start_new_session=True)
            remaining = max(0.0, WHOLE - (time.monotonic() - PARENT_IMPORT_CLOCK))
            try:
                exit_code = child.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                timed_out = True
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:1024]}
    finally:
        if child is not None and (child.poll() is None or group_is_absent(child.pid) is False):
            cleanup_start = time.monotonic()
            try:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                exit_code = child.wait(timeout=2)
            except Exception as exc:
                cleanup_error = {"type": type(exc).__name__, "message": str(exc)[:1024]}
            cleanup_seconds = time.monotonic() - cleanup_start
    if child is not None and exit_code is None:
        exit_code = child.poll()
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    group_absent = group_is_absent(child.pid) if child is not None else None
    after = {name: digest(ROOT / name) for name in PINS}
    outputs = {p.relative_to(OUT).as_posix(): digest(p)
               for p in sorted(OUT.rglob("*")) if p.is_file()}
    receipt = dict(request)
    receipt.update({
        "finished_before_receipt_publication_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "exit_code": exit_code, "timed_out": timed_out, "error": error,
        "cleanup_error": cleanup_error, "cleanup_seconds": cleanup_seconds,
        "child_pid": child.pid if child is not None else None, "group_absent": group_absent,
        "prepublication_parent_seconds": time.monotonic() - PARENT_IMPORT_CLOCK,
        "child_cpu_seconds": (usage_after.ru_utime + usage_after.ru_stime
                              - usage_before.ru_utime - usage_before.ru_stime),
        "child_peak_rss_bytes": usage_after.ru_maxrss * 1024,
        "source_after": after, "source_unchanged": before == after, "outputs": outputs,
        "population_guarantee_established": False, "production_adopted": False,
        "candidate_accepted": False,
    })
    write_new(OUT / "ACTUAL_INVOCATION.json", receipt)
    final_outputs = {p.relative_to(OUT).as_posix(): digest(p)
                     for p in sorted(OUT.rglob("*")) if p.is_file()}
    total = sum(v["bytes"] for v in final_outputs.values())
    elapsed = time.monotonic() - PARENT_IMPORT_CLOCK
    succeeded = (not error and not cleanup_error and not timed_out and exit_code == 0
                 and before == after and group_absent is True and elapsed <= WHOLE
                 and cleanup_seconds <= 2 and total <= CAP)
    print(json.dumps({"actual_invocation_complete": succeeded, "exit_code": exit_code,
                      "postpublication_parent_seconds": elapsed,
                      "actual_output_bytes_including_receipt": total,
                      "receipt": digest(OUT / "ACTUAL_INVOCATION.json"),
                      "child_cpu_seconds": receipt["child_cpu_seconds"],
                      "child_peak_rss_bytes": receipt["child_peak_rss_bytes"],
                      "group_absent": group_absent, "timed_out": timed_out,
                      "error": error, "cleanup_error": cleanup_error}, sort_keys=True))
    return 0 if succeeded else 1

if __name__ == "__main__":
    raise SystemExit(main())
