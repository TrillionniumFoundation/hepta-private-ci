"""One bounded local engineering invocation; refuses to overwrite its evidence."""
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
SOURCE = ROOT / "verify_gap_structure.py"
DEPENDENCY = Path("/tmp/hepta-reset-fisher-moments-20261216-c6ca360c/derive_reset_fisher_moments.py")
SOURCE_SHA = "4767bea474aafb947fb79a8d1f8d49cdc71aa1777ca2c062782d0f3956196951"
DEPENDENCY_SHA = "745331146aa40be333d78ece212ffe2dd71e9f79930bc3979984a842d9827286"


def identity(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    for path, digest in ((SOURCE, SOURCE_SHA), (DEPENDENCY, DEPENDENCY_SHA)):
        if identity(path)["sha256"] != digest:
            raise ValueError("frozen source identity mismatch")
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
        resource.setrlimit(resource.RLIMIT_CPU, (9, 9))
        os.nice(15)

    command = [sys.executable, "-I", "-B", str(SOURCE), "--envelope-source", str(DEPENDENCY),
               "--output", str(ROOT / "verification.json")]
    started = time.perf_counter()
    completed = subprocess.run(command, preexec_fn=limits, timeout=10, capture_output=True, check=False)
    elapsed = time.perf_counter() - started
    (ROOT / "oracle.stdout.txt").write_bytes(completed.stdout)
    (ROOT / "oracle.stderr.txt").write_bytes(completed.stderr)
    result = json.loads((ROOT / "verification.json").read_bytes()) if completed.returncode == 0 else {}
    passed = (completed.returncode == 0 and result.get("complete") is True
              and result.get("groups_passed") == 7 and result.get("source_sha256") == SOURCE_SHA
              and result.get("envelope_source_sha256") == DEPENDENCY_SHA)
    for path, digest in ((SOURCE, SOURCE_SHA), (DEPENDENCY, DEPENDENCY_SHA)):
        if identity(path)["sha256"] != digest:
            passed = False
    receipt = {"schema": "hepta-gap-structure-bounded-engineering-run-v1", "complete": passed,
        "started_utc": started_utc, "python_version": platform.python_version(), "executable": sys.executable,
        "command": command, "source": identity(SOURCE), "dependency": identity(DEPENDENCY),
        "limits": {"cpu_affinity": [cpu], "single_cpu": True, "address_space_bytes": 268435456,
                   "cpu_seconds": 9, "wall_seconds": 10, "nice_increment": 15},
        "exit_code": completed.returncode, "elapsed_wall_seconds": elapsed,
        "child_max_rss_KiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "artifacts": [identity(ROOT / name) for name in ("verification.json", "oracle.stdout.txt", "oracle.stderr.txt")
                      if (ROOT / name).exists()],
        "scope": "standard-library deterministic engineering oracle; no law sampling, model or scientific trial"}
    (ROOT / "engineering_run_receipt.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(receipt))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
