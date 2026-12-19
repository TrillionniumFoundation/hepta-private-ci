"""Single bounded execution of the predeclared exact algebra check."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

EXPECTED = "15d028b482c8b5f3a13530fdc987cb349ec02c4f7b239fd043661d4a3626be6d"
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "exact_secant_counterexample.py"
OUTPUT = ROOT / "actual_v1"


def limits():
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {allowed[0]})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))


def main():
    OUTPUT.mkdir(exist_ok=False)
    record = {
        "schema": "hepta.exact-algebra.runtime-receipt.v1",
        "status": "starting", "python": sys.version,
        "platform": platform.platform(), "optimize": sys.flags.optimize,
        "source_sha256_expected": EXPECTED,
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "limits": {"cpu_affinity_count": 1, "address_space_bytes": 268435456,
                   "cpu_seconds": 5, "wall_seconds": 10},
        "command": [sys.executable, "-I", "-B", str(SOURCE)],
        "training": False, "model_calls": 0, "scientific_quality_claim": False,
    }
    def save():
        (OUTPUT / "runtime_receipt.json").write_text(
            json.dumps(record, indent=2, allow_nan=False)+"\n")
    save()
    started = time.monotonic()
    try:
        if sys.flags.optimize != 0:
            raise RuntimeError("execution must retain assertions")
        before = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        if before != EXPECTED:
            raise RuntimeError("source identity mismatch before execution")
        result = subprocess.run(record["command"], cwd=ROOT, preexec_fn=limits,
                                env={"LC_ALL": "C.UTF-8"}, capture_output=True,
                                timeout=10, check=False)
        (OUTPUT / "stdout.json").write_bytes(result.stdout)
        (OUTPUT / "stderr.txt").write_bytes(result.stderr)
        record.update(exit_code=result.returncode, timed_out=False,
                      stdout_bytes=len(result.stdout), stderr_bytes=len(result.stderr))
        if result.returncode != 0:
            raise RuntimeError("exact algebra child did not succeed")
        parsed = json.loads(result.stdout)
        if [row["total_steps"] for row in parsed["rows"]] != [3, 8, 32]:
            raise RuntimeError("unexpected algebra cohort")
        if parsed["source_sha256"] != EXPECTED:
            raise RuntimeError("child source identity mismatch")
        after = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        if after != before:
            raise RuntimeError("source changed during execution")
        record.update(status="passed", source_sha256_before=before,
                      source_sha256_after=after, verified_cases=3)
    except subprocess.TimeoutExpired as exc:
        (OUTPUT / "stdout.json").write_bytes(exc.stdout or b"")
        (OUTPUT / "stderr.txt").write_bytes(exc.stderr or b"")
        record.update(status="failed", timed_out=True, traceback=traceback.format_exc())
    except BaseException:
        record.update(status="failed", traceback=traceback.format_exc())
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record.update(elapsed_seconds=time.monotonic()-started,
                  child_cpu_seconds=usage.ru_utime+usage.ru_stime,
                  child_maxrss_kib=usage.ru_maxrss)
    save()
    print(json.dumps({key: record[key] for key in (
        "status", "elapsed_seconds", "child_cpu_seconds", "child_maxrss_kib")}))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
