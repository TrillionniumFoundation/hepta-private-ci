"""Run one sealed state-probe phase and retain complete process cost."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=("fit", "evaluate"))
fields = ("query-study", "solver-study", "graph-fit", "input-root", "output")
for field in fields:
    parser.add_argument("--" + field, type=Path, required=True)
parser.add_argument("--fit-dir", type=Path)
args = parser.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)
receipt_path = args.output.parent / (args.output.name + "_outer_receipt.json")
log_path = args.output.parent / (args.output.name + "_process.log")
if args.output.exists() or receipt_path.exists() or log_path.exists():
    raise FileExistsError("preserve previous attempts")
command = [sys.executable, str(Path(__file__).with_name("state_probe.py")), args.mode]
for field in fields:
    command += ["--" + field, str(getattr(args, field.replace("-", "_")))]
if args.fit_dir is not None:
    command += ["--fit-dir", str(args.fit_dir)]
environment = os.environ.copy()
for name in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "BLIS_NUM_THREADS",
):
    environment[name] = "1"
environment["PYTHONDONTWRITEBYTECODE"] = "1"
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = time.perf_counter()
receipt = {
    "started_at_utc": datetime.now(timezone.utc).isoformat(),
    "argv": command,
    "wall_limit_seconds": 180,
    "timeout": False,
    "numerical_threads": 1,
    "gpu_used": False,
}
with log_path.open("x") as log:
    child = subprocess.Popen(
        command, stdout=log, stderr=subprocess.STDOUT, env=environment
    )
    try:
        code = child.wait(timeout=180)
    except subprocess.TimeoutExpired:
        child.kill()
        code = child.wait()
        receipt["timeout"] = True
after = resource.getrusage(resource.RUSAGE_CHILDREN)
receipt.update(
    exit_code=code,
    wall_seconds_including_imports=time.perf_counter() - started,
    cpu_user_seconds=after.ru_utime - before.ru_utime,
    cpu_system_seconds=after.ru_stime - before.ru_stime,
    peak_rss_kib=after.ru_maxrss,
)
receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(receipt), flush=True)
raise SystemExit(code if code >= 0 else 1)
