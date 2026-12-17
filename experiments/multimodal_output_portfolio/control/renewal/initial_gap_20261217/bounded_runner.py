"""Run the frozen independent oracle once under bounded local resources."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
KERNEL = Path("/tmp/hepta-initial-gap-root-20261217/initial_gap_kernel.py")
SOURCE = ROOT / "verify_initial_gap.py"
FILES = [KERNEL, SOURCE, Path(__file__).resolve()]
EXPECTED = {
    KERNEL.name: "09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac",
    SOURCE.name: "51be3078f97594e1ec1f0280484a38a75ebd085a827412fec826c4f8810dd9f8",
}
def identity(path):
    raw = path.read_bytes()
    return {"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
initial = [identity(path) for path in FILES]
if any(item["sha256"] != EXPECTED[item["name"]] for item in initial if item["name"] in EXPECTED):
    raise SystemExit("source identity mismatch")
if any((ROOT / name).exists() for name in ("execution_receipt.json", "verification.json", "stdout.log", "stderr.log")):
    raise SystemExit("refusing to overwrite an earlier execution")
cpu = min(os.sched_getaffinity(0))
def limit_child():
    os.sched_setaffinity(0, {cpu})
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
env = os.environ.copy()
env.update({key: "1" for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
                               "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")})
env["PYTHONDONTWRITEBYTECODE"] = "1"
command = [sys.executable, str(SOURCE), "--kernel", str(KERNEL),
           "--output", str(ROOT / "verification.json")]
started = datetime.now(timezone.utc).isoformat()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
clock = time.monotonic()
timed_out = False
with (ROOT / "stdout.log").open("xb") as out, (ROOT / "stderr.log").open("xb") as err:
    try:
        run = subprocess.run(command, stdout=out, stderr=err, env=env,
                             preexec_fn=limit_child, timeout=30, check=False)
        exit_code = run.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        exit_code = None
wall = time.monotonic() - clock
after = resource.getrusage(resource.RUSAGE_CHILDREN)
final = [identity(path) for path in FILES]
outputs = [identity(ROOT / name) for name in ("verification.json", "stdout.log", "stderr.log")
           if (ROOT / name).exists()]
receipt = {
    "schema": "hepta-bounded-local-engineering-execution-v1",
    "scope": "independent gap-coordinate kernel engineering only; no scientific cohort",
    "started_utc": started, "ended_utc": datetime.now(timezone.utc).isoformat(),
    "executable": sys.executable, "python": sys.version,
    "command": command, "source_before": initial, "source_after": final,
    "source_unchanged": initial == final,
    "limits": {"cpu_affinity": [cpu], "nice_increment": 10,
               "cpu_seconds_soft": 15, "cpu_seconds_hard": 16,
               "address_space_bytes": 512 * 1024**2, "wall_seconds": 30,
               "numeric_library_threads": 1},
    "exit_code": exit_code, "timed_out": timed_out,
    "wall_seconds": wall, "child_user_seconds": after.ru_utime - before.ru_utime,
    "child_system_seconds": after.ru_stime - before.ru_stime,
    "child_max_rss_bytes": after.ru_maxrss * 1024, "outputs": outputs,
}
(ROOT / "execution_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if exit_code == 0 and not timed_out and initial == final else 1)
