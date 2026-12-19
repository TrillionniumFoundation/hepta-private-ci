#!/usr/bin/env python3
"""One bounded standard-library engineering execution; never trains a model."""
import datetime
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

ROOT = Path(__file__).resolve().parent
EXPECTED_SOURCE = "ee703e07d8792181372444988d299e88ea441324898963929c11e3bf5e849312"
MEMORY = 268435456
OPERATION = "merton-ce-moment-identity-20261216-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


started = time.perf_counter()
report = {"schema": "hepta-bounded-merton-engineering-run-v1", "operation_key": OPERATION,
    "status": "failed", "python": platform.python_version(), "executable": sys.executable,
    "scope": "standard-library finite-law oracle", "random_draws": 0, "training_updates": 0,
    "gpu_requested": False, "started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "requested_supervisor_limits": {"wall_seconds": 10, "cpu_quota_percent": 100, "memory_max_bytes": MEMORY},
    "oracle_subprocess_timeout_seconds": 8}
stdout, stderr = b"", b""
try:
    if platform.python_version() != "3.14.4" or sys.platform != "linux":
        raise RuntimeError("this execution requires the declared ROG Linux Python 3.14.4")
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (9, 9))
    report["observed_local_limits"] = {"cpu_affinity": sorted(os.sched_getaffinity(0)),
        "address_space_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
        "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU))}
    source = ROOT/"verify_merton_gaussian_ce.py"
    raw_source = source.read_bytes()
    if sha(raw_source) != EXPECTED_SOURCE:
        raise RuntimeError("frozen oracle source mismatch")
    report["source"] = {"bytes": len(raw_source), "sha256": sha(raw_source)}
    runner_raw = Path(__file__).read_bytes()
    report["runner"] = {"bytes": len(runner_raw), "sha256": sha(runner_raw)}
    output = ROOT/"verification.json"
    if output.exists():
        raise RuntimeError("verification output must be new")
    completed = subprocess.run([sys.executable, "-I", "-B", str(source), "--output", str(output)],
        cwd=ROOT, capture_output=True, timeout=8, check=False)
    stdout, stderr = completed.stdout, completed.stderr
    report["oracle_returncode"] = completed.returncode
    if completed.returncode != 0:
        raise RuntimeError("oracle returned failure")
    raw = output.read_bytes()
    result = json.loads(raw)
    if (result["status"] != "passed" or result["source_sha256"] != EXPECTED_SOURCE
            or result["python"] != "3.14.4" or len(result["cases"]) != 2
            or not all("moment_identity" in case and "moment_certificate" not in case for case in result["cases"])):
        raise RuntimeError("oracle output contract mismatch")
    report["verification"] = {"bytes": len(raw), "sha256": sha(raw), "status": result["status"],
                              "cases": len(result["cases"]), "oracle_wall_seconds": result["wall_seconds"]}
    report["status"] = "passed"
except Exception:
    report["failure"] = traceback.format_exc()
finally:
    (ROOT/"oracle.stdout.txt").write_bytes(stdout)
    (ROOT/"oracle.stderr.txt").write_bytes(stderr)
    report["stdout"] = {"bytes": len(stdout), "sha256": sha(stdout)}
    report["stderr"] = {"bytes": len(stderr), "sha256": sha(stderr)}
    report["wrapper_wall_seconds"] = time.perf_counter()-started
    report["child_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    report["finished_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    (ROOT/"engineering_run_receipt.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n",
                                                    encoding="utf-8")
print(json.dumps(report, sort_keys=True))
raise SystemExit(0 if report["status"] == "passed" else 1)
