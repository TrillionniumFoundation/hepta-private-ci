"""Root-owned bounded, create-only execution of the frozen interval checks."""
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
import time

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual_run_01"
PINS = {
    "empirical_entropic_interval.py": "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a",
    "verify_empirical_interval.py": "f7c139590358f246766645efc3f391ea301e96e735e5ee13e9f806184b23aaa8",
}

def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    before = {name: digest(ROOT / name) for name in PINS}
    if any(before[name]["sha256"] != expected for name, expected in PINS.items()):
        raise ValueError("frozen source mismatch; candidate not started")
    OUT.mkdir(exist_ok=False)
    selected_cpu = min(os.sched_getaffinity(0))
    argv = [sys.executable, "-I", "-B", str(ROOT / "verify_empirical_interval.py"),
            "--core", str(ROOT / "empirical_entropic_interval.py"),
            "--output", str(OUT / "verification.json")]
    request = {
        "schema": "empirical-entropic-interval-actual-invocation-v1",
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "argv": argv, "cwd": str(ROOT), "source_before": before,
        "parent_source": digest(Path(__file__)), "python": sys.version,
        "platform": platform.platform(), "machine": platform.machine(),
        "limits": {"cpu_soft_seconds": 5, "cpu_hard_seconds": 6,
                   "address_space_bytes": 134217728, "file_bytes": 262144,
                   "wall_seconds": 10, "cpu_affinity": [selected_cpu]},
        "scope": "eight fixed core calls, four enclosed Decimal references, 26 fixed rejections",
    }
    (OUT / "REQUEST.json").write_text(json.dumps(request, indent=2) + "\n")

    def bound_child():
        os.sched_setaffinity(0, {selected_cpu})
        resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
        resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
        resource.setrlimit(resource.RLIMIT_FSIZE, (262144, 262144))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    timed_out, error, exit_code, child = False, None, None, None
    try:
        with (OUT / "stdout.log").open("xb") as stdout, (OUT / "stderr.log").open("xb") as stderr:
            child = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr,
                                     preexec_fn=bound_child, start_new_session=True)
            try:
                exit_code = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(child.pid, signal.SIGKILL)
                exit_code = child.wait(timeout=2)
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    elapsed = time.monotonic() - start
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    group_absent = None
    if child is not None:
        try:
            os.killpg(child.pid, 0)
            group_absent = False
        except ProcessLookupError:
            group_absent = True
        except PermissionError:
            group_absent = None
    after = {name: digest(ROOT / name) for name in PINS}
    receipt = dict(request)
    receipt.update({
        "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "exit_code": exit_code, "timed_out": timed_out, "error": error,
        "child_pid": child.pid if child is not None else None, "group_absent": group_absent,
        "wall_seconds": elapsed,
        "child_cpu_seconds": (usage_after.ru_utime + usage_after.ru_stime
                              - usage_before.ru_utime - usage_before.ru_stime),
        "child_peak_rss_bytes": usage_after.ru_maxrss * 1024,
        "source_after": after, "source_unchanged": before == after,
        "outputs": {path.name: digest(path) for path in sorted(OUT.iterdir())},
        "population_guarantee_established": False,
        "production_adopted": False, "candidate_accepted": False,
    })
    (OUT / "ACTUAL_INVOCATION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))
    if error or timed_out or exit_code != 0 or before != after or group_absent is not True:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
