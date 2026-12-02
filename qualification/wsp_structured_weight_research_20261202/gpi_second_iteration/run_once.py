"""Launch the already frozen program once and record waited process cost.

This wrapper never constructs a second proposal, retries, or changes inputs.
Its watchdog only bounds a nonresponsive child beyond the program's two
separate 60-second phase alarms. Scientific phase limits remain in program.py.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"
plan = json.loads((ROOT / "PROTOCOL_FROZEN.json").read_text())
assert plan["status"] == "FROZEN_AFTER_PARENT_SOURCE_REVIEW"
assert hashlib.sha256((ROOT / "program.py").read_bytes()).hexdigest() == plan["source"]["sha256"]
assert not (ROOT / "actual_v1").exists()
assert not (ROOT / "EXTERNAL_COST.json").exists()
env = os.environ.copy()
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[key] = "1"
started = time.monotonic()
timed_out = False
with (ROOT / "stdout.txt").open("xb") as stdout, (ROOT / "stderr.txt").open("xb") as stderr:
    process = subprocess.Popen([PYTHON, str(ROOT / "program.py")], cwd=str(ROOT), env=env,
                               stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                               start_new_session=True)
    while True:
        waited_pid, status, usage = os.wait4(process.pid, os.WNOHANG)
        if waited_pid:
            break
        if time.monotonic() - started >= 130:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            waited_pid, status, usage = os.wait4(process.pid, 0)
            break
        time.sleep(0.05)
    returncode = os.waitstatus_to_exitcode(status)
    process.returncode = returncode
record = {
    "schema": "hepta.waited_process_cost.v1",
    "program_source_sha256": plan["source"]["sha256"],
    "frozen_protocol_sha256": hashlib.sha256((ROOT / "PROTOCOL_FROZEN.json").read_bytes()).hexdigest(),
    "wrapper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "returncode": returncode,
    "outer_watchdog_fired": timed_out,
    "waited_user_cpu_seconds": usage.ru_utime,
    "waited_system_cpu_seconds": usage.ru_stime,
    "waited_total_cpu_seconds": usage.ru_utime + usage.ru_stime,
    "wall_seconds": time.monotonic() - started,
    "maximum_rss_kib": usage.ru_maxrss,
    "scope": "Single child process including all completed or failed phases and artifact writes. No retries. Outer watchdog does not extend either internal phase budget."
}
with (ROOT / "EXTERNAL_COST.json").open("x") as stream:
    json.dump(record, stream, sort_keys=True, indent=2, allow_nan=False)
    stream.write("\n")
print(json.dumps(record, sort_keys=True), flush=True)
sys.exit(0 if returncode == 0 else 1)
