"""Single local producer invocation with frozen source identities and costs."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parent
    execution = root / "execution_original_v1"
    output = root / "results_original_v1"
    execution.mkdir(exist_ok=False)
    manifest = json.loads((root / "SOURCE_FREEZE.json").read_text())
    before = {row["file"]: digest(root / row["file"]) for row in manifest["files"]}
    expected = {row["file"]: row["sha256"] for row in manifest["files"]}
    if before != expected:
        (execution / "source_identity_failure.json").write_text(json.dumps({"actual": before, "expected": expected}, indent=2) + "\n")
        raise RuntimeError("Frozen source identity mismatch; no producer invocation")
    env = os.environ.copy()
    requested_threads = {key: "1" for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
    env.update(requested_threads)
    command = [sys.executable, "-B", str(root / "qualify_terminal_square.py"), str(output)]

    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
        resource.setrlimit(resource.RLIMIT_CPU, (60, 60))

    begin = time.perf_counter()
    timeout = False
    launch_exception = None
    with (execution / "stdout.txt").open("wb") as stdout, (execution / "stderr.txt").open("wb") as stderr:
        try:
            run = subprocess.run(command, cwd=root, env=env, stdout=stdout, stderr=stderr,
                                 preexec_fn=limits, timeout=120, check=False)
            exit_code = run.returncode
        except subprocess.TimeoutExpired:
            timeout = True
            exit_code = None
        except Exception as exc:
            launch_exception = {"type": type(exc).__name__, "message": str(exc)}
            exit_code = None
    elapsed = time.perf_counter() - begin
    after = {row["file"]: digest(root / row["file"]) for row in manifest["files"]}
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"schema": "hcsn.terminal-square.controller.v1", "command": command,
               "python": platform.python_version(), "exit_code": exit_code, "timed_out": timeout,
               "launch_exception": launch_exception, "requested_thread_environment": requested_threads,
               "thread_scope": "Environment requests; no native BLAS thread getter or CPU affinity verification.",
               "wall_seconds": elapsed, "child_user_seconds": usage.ru_utime,
               "child_system_seconds": usage.ru_stime, "child_maxrss_bytes_linux": usage.ru_maxrss * 1024,
               "limits": {"address_space_bytes": 1024 ** 3, "cpu_seconds": 60, "wall_timeout_seconds": 120},
               "source_before": before, "source_after": after, "source_identities_unchanged": before == after,
               "source_freeze_sha256": digest(root / "SOURCE_FREEZE.json"),
               "stdout_bytes": (execution / "stdout.txt").stat().st_size,
               "stderr_bytes": (execution / "stderr.txt").stat().st_size,
               "scientific_summary_exists": (output / "summary.json").exists()}
    (execution / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(json.dumps(receipt, allow_nan=False))
    return 0 if exit_code == 0 and not timeout and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
