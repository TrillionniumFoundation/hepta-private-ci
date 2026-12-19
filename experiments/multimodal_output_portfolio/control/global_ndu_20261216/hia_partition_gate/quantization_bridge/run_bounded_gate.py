"""One isolated, resource-bounded execution of the frozen finite oracle."""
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
import traceback


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "actual_v1"
EXPECTED = {
    "partition_quantization.py": "83b762fca413a05e38c3189534c029f53acc2659f3e2ee2305e6c8b5226e907f",
    "verify_partition_quantization.py": "a2fe56ce439a13dfc142c2cf89c04c548044fbfa91cfb525c7f05a28a66ce1f1",
}


def require(condition, explanation):
    if not condition:
        raise RuntimeError(explanation)


def hashes():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in EXPECTED}


def limits():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))


def group_exists(group):
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    return True


def main():
    OUTPUT.mkdir(exist_ok=False)
    record = {"schema": "hepta.partition-quantization.runtime.v1", "status": "starting",
              "python": sys.version, "platform": platform.platform(),
              "optimize": sys.flags.optimize,
              "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "source_pins": EXPECTED,
              "limits": {"cpu_count": 1, "address_space_bytes": 268435456,
                         "cpu_soft_seconds": 5, "cpu_hard_seconds": 6,
                         "wall_seconds": 10, "nice_adjustment": 15},
              "command": [sys.executable, "-I", "-B", str(ROOT / "verify_partition_quantization.py")],
              "model_calls": 0, "HIA_calls": 0, "scientific_quality_claim": False}
    child = None
    stdout = b""
    stderr = b""
    started = time.monotonic()
    def save():
        (OUTPUT / "runtime_receipt.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    save()
    try:
        require(sys.flags.optimize == 0, "optimized supervisor outside protocol")
        record["source_sha256_before"] = hashes()
        require(record["source_sha256_before"] == EXPECTED, "source identity differs before execution")
        child = subprocess.Popen(record["command"], cwd=ROOT, env={"LC_ALL": "C.UTF-8"},
                                 preexec_fn=limits, start_new_session=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        record["owned_process_group"] = child.pid
        save()
        try:
            stdout, stderr = child.communicate(timeout=10)
            record["timed_out"] = False
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
            if group_exists(child.pid):
                os.killpg(child.pid, signal.SIGKILL)
            stdout, stderr = child.communicate(timeout=2)
        record["exit_code"] = child.returncode
        require(not record["timed_out"] and child.returncode == 0, "finite oracle did not succeed")
        parsed = json.loads(stdout)
        require(parsed["status"] == "passed" and parsed["optimize"] == 0, "invalid child status")
        require(parsed["source_sha256"] == EXPECTED["partition_quantization.py"] and
                parsed["verifier_sha256"] == EXPECTED["verify_partition_quantization.py"],
                "child source pins differ")
        counts = {"lattice": len(parsed["lattice"]["rows"]), "boundaries": len(parsed["boundaries"]),
                  "sharpness": len(parsed["sharpness"]), "rejections": len(parsed["rejections"]),
                  "abi": len(parsed["abi"])}
        require(counts == {"lattice": 3168, "boundaries": 10, "sharpness": 3, "rejections": 25, "abi": 9},
                "predeclared finite cohort changed")
        record["checked_counts"] = counts
        record["status"] = "passed"
    except BaseException:
        record["status"] = "failed"
        record["traceback"] = traceback.format_exc()
    finally:
        if child is not None and group_exists(child.pid):
            os.killpg(child.pid, signal.SIGKILL)
            record["unexpected_lingering_group"] = True
            record["status"] = "failed"
            if child.poll() is None:
                stdout, stderr = child.communicate(timeout=2)
        record["owned_process_group_absent"] = child is None or not group_exists(child.pid)
        if not record["owned_process_group_absent"]:
            record["status"] = "failed"
        (OUTPUT / "stdout.json").write_bytes(stdout)
        (OUTPUT / "stderr.txt").write_bytes(stderr)
        try:
            record["source_sha256_after"] = hashes()
        except Exception as error:
            record["source_identity_error"] = type(error).__name__ + ": " + str(error)
            record["status"] = "failed"
        if record.get("source_sha256_after") != EXPECTED:
            record["status"] = "failed"
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(elapsed_seconds=time.monotonic() - started,
                      children_cpu_seconds=usage.ru_utime + usage.ru_stime,
                      children_maxrss_kib=usage.ru_maxrss,
                      stdout_bytes=len(stdout), stderr_bytes=len(stderr),
                      stdout_sha256=hashlib.sha256(stdout).hexdigest(),
                      stderr_sha256=hashlib.sha256(stderr).hexdigest())
        record["overall_wall_limit_passed"] = record["elapsed_seconds"] <= 10
        if not record["overall_wall_limit_passed"]:
            record["status"] = "failed"
        save()
    print(json.dumps({key: record[key] for key in (
        "status", "elapsed_seconds", "children_cpu_seconds", "children_maxrss_kib",
        "owned_process_group_absent", "stdout_bytes", "stderr_bytes")}))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
