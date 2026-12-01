"""One create-only invocation of the reviewed existing owner; no scientific imports."""
import time
T0, C0 = time.monotonic(), time.process_time()
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).parent
REQUEST = ROOT / "REQUEST.json"
EXPECTED = '0ca2ed6888f2a6350ed7ff9cff3cde81e9a822724673959900ee7a4588a1ec0d'
PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3"
OWNER = ROOT.parent / "source" / "owned_process.py"

def write(name, obj):
    raw = (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with (ROOT / name).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

if sorted(os.sched_getaffinity(0)) != [5]:
    raise ValueError("frozen CPU5 launcher affinity")
raw = REQUEST.read_bytes()
if hashlib.sha256(raw).hexdigest() != EXPECTED:
    raise ValueError("unique original request SHA")
argv = [PYTHON, "-B", str(OWNER), str(REQUEST), EXPECTED]
write("EXECUTION_CLAIM.json", {"schema":"hepta.first-hit-memory.single-launch.v1",
    "request_sha256":EXPECTED, "argv":argv, "unix_time":time.time(),
    "affinity":sorted(os.sched_getaffinity(0)), "no_repeat_on_unknown":True})
result = {"schema":"hepta.first-hit-memory.external-wait.v1",
          "request_sha256":EXPECTED, "pid":None, "reaped":False, "exit_code":None,
          "owner_wait4_cpu_seconds":None, "error":None}
logs = []
process = None
try:
    logs = [(ROOT / name).open("xb") for name in ("EXTERNAL_STDOUT.log", "EXTERNAL_STDERR.log")]
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1], close_fds=True)
    result["pid"] = process.pid
    write("LAUNCH_ACK.json", {"request_sha256":EXPECTED, "pid":process.pid, "unix_time":time.time()})
    observed, status, usage = os.wait4(process.pid, 0)
    if observed != process.pid:
        raise RuntimeError("external waited process identity")
    result.update(reaped=True, wait_status=status, exit_code=os.waitstatus_to_exitcode(status),
                  owner_wait4_cpu_seconds=usage.ru_utime + usage.ru_stime)
    process.returncode = result["exit_code"]
except BaseException:
    result["error"] = traceback.format_exc()
finally:
    for stream in logs:
        try:
            stream.flush(); os.fsync(stream.fileno()); stream.close()
        except BaseException:
            result.setdefault("log_close_errors", []).append(traceback.format_exc())
result["outer_self_cpu_seconds"] = time.process_time() - C0
result["wall_seconds"] = time.monotonic() - T0
result["external_final_receipt_write_and_interpreter_tail_unmeasured"] = True
write("EXTERNAL_TERMINAL.json", result)
print(json.dumps(result, sort_keys=True))
raise SystemExit(0 if result["reaped"] and result["exit_code"] == 0 and result["error"] is None and not result.get("log_close_errors") else 1)
