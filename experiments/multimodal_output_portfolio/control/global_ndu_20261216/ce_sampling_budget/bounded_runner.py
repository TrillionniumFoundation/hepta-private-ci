#!/usr/bin/env python3
"""One bounded, local, standard-library engineering execution."""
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
SOURCE = ROOT / "ce_budget_oracle.py"
EXPECTED = "0aa1d8f9901d3bfb83d038c9833d130338a500e1c5953ce1da8fff2e1091dc76"
OUTPUT = ROOT / "verification.json"
RECEIPT = ROOT / "execution_receipt.json"
if RECEIPT.exists() or OUTPUT.exists():
    raise RuntimeError("refuse to overwrite a prior execution")
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
if digest(SOURCE) != EXPECTED:
    raise RuntimeError("source identity mismatch")
cpu = min(os.sched_getaffinity(0))
def limits():
    os.sched_setaffinity(0, {cpu})
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)

bootstrap = (
    "import json,os,resource,runpy,sys;"
    "print('EXECUTION_PROFILE '+json.dumps({'affinity':sorted(os.sched_getaffinity(0)),"
    "'rlimit_cpu':resource.getrlimit(resource.RLIMIT_CPU),"
    "'rlimit_as':resource.getrlimit(resource.RLIMIT_AS),"
    "'nice':os.getpriority(os.PRIO_PROCESS,0)}),flush=True);"
    "sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')"
)
command = [sys.executable, "-c", bootstrap, str(SOURCE), "--output", str(OUTPUT)]
started = time.perf_counter()
utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
error = None
try:
    run = subprocess.run(command, capture_output=True, timeout=12, preexec_fn=limits,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    code, stdout, stderr = run.returncode, run.stdout, run.stderr
except subprocess.TimeoutExpired as exc:
    code, stdout, stderr = None, exc.stdout or b"", exc.stderr or b""
    error = "local engineering wall timeout"
elapsed = time.perf_counter() - started
(ROOT / "stdout.log").write_bytes(stdout)
(ROOT / "stderr.log").write_bytes(stderr)
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
result = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else None
files = {}
for path in [SOURCE, Path(__file__), OUTPUT, ROOT / "stdout.log", ROOT / "stderr.log"]:
    if path.exists():
        files[path.name] = {"bytes": path.stat().st_size, "sha256": digest(path)}
receipt = {
    "schema": "hepta.ce-budget-local-engineering-execution.v1",
    "started_at_utc": utc, "python": sys.version, "executable": sys.executable,
    "platform": platform.platform(), "cpu_affinity_requested": [cpu],
    "cpu_soft_seconds": 8, "address_space_bytes": 256 * 1024 * 1024, "wall_cap_seconds": 12,
    "elapsed_seconds": elapsed, "child_user_seconds": usage.ru_utime,
    "child_system_seconds": usage.ru_stime, "child_peak_rss_bytes": usage.ru_maxrss * 1024,
    "exit_code": code, "error": error, "source_unmodified": digest(SOURCE) == EXPECTED,
    "complete": code == 0 and bool(result and result["complete"]), "files": files,
    "engineering_only": True, "scientific_training_or_cloud_execution": False,
    "new_dependencies_installed": False,
}
RECEIPT.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
print(json.dumps(receipt, indent=2, allow_nan=False))
raise SystemExit(0 if receipt["complete"] else 1)

