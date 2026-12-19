"""Run the frozen finite-tree oracle once with recorded local CPU limits."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "verify_trajectory_ce.py"
SOURCE_SHA = "d60819fb8c6b1269210d4b7728172cce5c5452c1b5c41148c0e3c40374b19c25"


def identity(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    if identity(SOURCE)["sha256"] != SOURCE_SHA:
        raise ValueError("frozen source mismatch")
    if (ROOT / "verification.json").exists() or (ROOT / "engineering_run_receipt.json").exists():
        raise FileExistsError("preserve existing execution evidence")
    fd = os.open(ROOT / "invocation_started.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    started_utc = datetime.now(timezone.utc).isoformat()
    with os.fdopen(fd, "w") as stream:
        json.dump({"started_utc": started_utc, "source_sha256": SOURCE_SHA}, stream)
    cpu = min(os.sched_getaffinity(0))

    def limits():
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        os.nice(15)

    command = [sys.executable, "-I", "-B", str(SOURCE), "--output", str(ROOT / "verification.json")]
    started = time.perf_counter()
    execution_error = None
    try:
        completed = subprocess.run(command, preexec_fn=limits, timeout=20, capture_output=True, check=False)
        stdout, stderr, returncode = completed.stdout, completed.stderr, completed.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, returncode = error.stdout or b"", error.stderr or b"", None
        execution_error = "wall timeout; subprocess.run killed and waited for its child"
    elapsed = time.perf_counter() - started
    (ROOT / "oracle.stdout.txt").write_bytes(stdout)
    (ROOT / "oracle.stderr.txt").write_bytes(stderr)
    result = json.loads((ROOT / "verification.json").read_bytes()) if returncode == 0 else {}
    passed = (returncode == 0 and result.get("complete") is True and result.get("groups_passed") == 6
              and result.get("source_sha256") == SOURCE_SHA and identity(SOURCE)["sha256"] == SOURCE_SHA)
    receipt = {"schema": "hepta-trajectory-ce-bounded-engineering-run-v1", "complete": passed,
        "started_utc": started_utc, "python_version": platform.python_version(), "executable": sys.executable,
        "command": command, "source": identity(SOURCE), "execution_error": execution_error,
        "limits": {"cpu_affinity": [cpu], "single_cpu": True, "address_space_bytes": 268435456,
                   "cpu_seconds": 10, "wall_seconds": 20, "nice_increment": 15},
        "exit_code": returncode, "elapsed_wall_seconds": elapsed,
        "child_max_rss_KiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "artifacts": [identity(ROOT / name) for name in ("verification.json", "oracle.stdout.txt", "oracle.stderr.txt")
                      if (ROOT / name).exists()],
        "scope": "deterministic finite-tree standard-library oracle; no reset sampling, model or scientific trial"}
    (ROOT / "engineering_run_receipt.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(receipt))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
