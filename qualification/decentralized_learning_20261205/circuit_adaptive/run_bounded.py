"""Bound and record complete forward-only graph-search subprocesses."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

p = argparse.ArgumentParser()
p.add_argument("mode", choices=("fit", "evaluate"))
p.add_argument("--input-root", type=Path, required=True)
p.add_argument("--base-study", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
p.add_argument("--fit-dir", type=Path)
a = p.parse_args()
a.output.parent.mkdir(parents=True, exist_ok=True)
receipt = a.output.parent / (a.output.name + "_outer_receipt.json")
log = a.output.parent / (a.output.name + "_process.log")
if a.output.exists() or receipt.exists() or log.exists():
    raise FileExistsError("preserve prior attempts")
cmd = [
    sys.executable,
    str(Path(__file__).with_name("adaptive.py")),
    a.mode,
    "--base-study",
    str(a.base_study),
    "--input-root",
    str(a.input_root),
    "--output",
    str(a.output),
]
if a.fit_dir is not None:
    cmd += ["--fit-dir", str(a.fit_dir)]
env = os.environ.copy()
for k in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "BLIS_NUM_THREADS",
):
    env[k] = "1"
env["PYTHONDONTWRITEBYTECODE"] = "1"
before = resource.getrusage(resource.RUSAGE_CHILDREN)
start = time.perf_counter()
result = {
    "started_at_utc": datetime.now(timezone.utc).isoformat(),
    "argv": cmd,
    "wall_limit_seconds": 180,
    "timeout": False,
    "numerical_threads": 1,
    "gpu_used": False,
}
with log.open("x") as f:
    child = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
    try:
        code = child.wait(timeout=180)
    except subprocess.TimeoutExpired:
        child.kill()
        code = child.wait()
        result["timeout"] = True
after = resource.getrusage(resource.RUSAGE_CHILDREN)
result.update(
    exit_code=code,
    wall_seconds_including_imports=time.perf_counter() - start,
    cpu_user_seconds=after.ru_utime - before.ru_utime,
    cpu_system_seconds=after.ru_stime - before.ru_stime,
    peak_rss_kib=after.ru_maxrss,
)
receipt.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result), flush=True)
raise SystemExit(code if code >= 0 else 1)
