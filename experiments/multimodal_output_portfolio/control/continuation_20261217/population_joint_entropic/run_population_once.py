"""Root-owned, bounded, one-shot execution of the frozen arithmetic checker."""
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


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual_run_01"
EXPECTED = "a72f127df0aa9b17d6762ea9fc9ee6eecb89e828d788fa4b85002232a149a2bf"


def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    source = ROOT / "check_population_bounds.py"
    before = digest(source)
    if before["sha256"] != EXPECTED:
        raise ValueError("frozen source mismatch; candidate was not started")
    OUT.mkdir(exist_ok=False)
    available = sorted(os.sched_getaffinity(0))
    selected_cpu = available[0]
    argv = [sys.executable, "-I", "-B", str(source), "--output", str(OUT / "checks.json")]
    request = {
        "schema": "population-arithmetic-actual-invocation-v1",
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "argv": argv, "cwd": str(ROOT), "source_before": before,
        "parent_source": digest(Path(__file__)),
        "limits": {"cpu_soft_seconds": 2, "cpu_hard_seconds": 3,
                   "address_space_bytes": 134217728, "file_bytes": 65536,
                   "wall_seconds": 10, "cpu_affinity": [selected_cpu]},
        "scientific_scope": "fixed Fraction and Decimal arithmetic only",
    }
    (OUT / "REQUEST.json").write_text(json.dumps(request, indent=2) + "\n")

    def bound_child():
        os.sched_setaffinity(0, {selected_cpu})
        resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
        resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
        resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    timed_out = False
    with (OUT / "stdout.log").open("xb") as stdout, (OUT / "stderr.log").open("xb") as stderr:
        child = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr,
                                 preexec_fn=bound_child, start_new_session=True)
        try:
            exit_code = child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(child.pid, signal.SIGKILL)
            exit_code = child.wait(timeout=2)
    elapsed = time.monotonic() - start
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = digest(source)
    receipt = dict(request)
    receipt.update({
        "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "exit_code": exit_code, "timed_out": timed_out,
        "wall_seconds": elapsed,
        "child_cpu_seconds": (usage_after.ru_utime + usage_after.ru_stime
                              - usage_before.ru_utime - usage_before.ru_stime),
        "child_peak_rss_bytes": usage_after.ru_maxrss * 1024,
        "source_after": after, "source_unchanged": before == after,
        "outputs": {path.name: digest(path) for path in sorted(OUT.iterdir())},
        "population_guarantee_established": False,
        "candidate_accepted": False,
    })
    (OUT / "ACTUAL_INVOCATION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))
    if timed_out or exit_code != 0 or before != after:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
