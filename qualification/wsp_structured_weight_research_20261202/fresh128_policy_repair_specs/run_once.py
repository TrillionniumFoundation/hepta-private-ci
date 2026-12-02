"""One waited execution of the reviewed exact abstract-policy diagnostic; no retries."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PROTOCOL = ROOT / "PROTOCOL_FROZEN.json"
plan = json.loads(PROTOCOL.read_text())
assert plan["status"] == "FROZEN_AFTER_PARENT_REVIEW"
assert hashlib.sha256((ROOT/"verify_specs.py").read_bytes()).hexdigest() == plan["source"]["sha256"]
assert not (ROOT/"actual_v1").exists()
assert not (ROOT/"EXTERNAL_COST.json").exists()
start = time.monotonic()
timed_out = False
with (ROOT/"stdout.txt").open("xb") as stdout, (ROOT/"stderr.txt").open("xb") as stderr:
    child = subprocess.Popen([sys.executable,str(ROOT/"verify_specs.py"),str(PROTOCOL)],
                             cwd=ROOT,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True)
    while True:
        pid,status,usage = os.wait4(child.pid,os.WNOHANG)
        if pid:
            break
        if time.monotonic()-start >= 35:
            timed_out = True
            os.killpg(child.pid,signal.SIGKILL)
            pid,status,usage = os.wait4(child.pid,0)
            break
        time.sleep(.05)
    code = os.waitstatus_to_exitcode(status)
    child.returncode = code
waited_cpu = usage.ru_utime+usage.ru_stime
actual = ROOT/"actual_v1"
scientific_result = actual/"RESULT.json"
complete_cost = actual/"COMPLETE_COST.json"
failure = actual/"FAILURE.json"
result_read_error = None
try:
    result_pass = (scientific_result.is_file() and
                   json.loads(scientific_result.read_text()).get("status") == "PASS")
except (OSError, ValueError, TypeError) as error:
    result_pass = False
    result_read_error = type(error).__name__ + ": " + str(error)
completed = code == 0 and result_pass and complete_cost.is_file() and not failure.exists()
wall = time.monotonic()-start
clock_limits_satisfied = waited_cpu <= 10 and wall <= 30
within_budget = completed and clock_limits_satisfied
owner_usage = resource.getrusage(resource.RUSAGE_SELF)
owner_cpu = owner_usage.ru_utime+owner_usage.ru_stime
completion_status = ("COMPLETE_PASS_WITHIN_BUDGET" if completed and within_budget else
                     "COMPLETE_PASS_OVER_BUDGET" if completed else "FAILED_OR_INCOMPLETE")
result = dict(status=completion_status,returncode=code,outer_watchdog_fired=timed_out,
              child_result_PASS=result_pass,child_complete_cost_present=complete_cost.is_file(),
              child_failure_present=failure.exists(),complete=completed,
              child_result_read_error=result_read_error,
              within_budget=within_budget,clock_limits_satisfied=clock_limits_satisfied,
              waited_user_cpu_seconds=usage.ru_utime,waited_system_cpu_seconds=usage.ru_stime,
              waited_total_cpu_seconds=waited_cpu,wall_seconds=wall,
              owner_CPU_seconds_before_receipt_write=owner_cpu,
              family_CPU_seconds_through_child_completion=waited_cpu+owner_cpu,
              maximum_rss_kib=usage.ru_maxrss,source_sha256=plan["source"]["sha256"],
              frozen_protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
              wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              scope="Entire one abstract-policy diagnostic child including final outputs. Owner CPU separately measured before this receipt write; no producer/model/RN/value-DP execution. Within-budget requires completed PASS/noFAILURE/exit0 and childCPU<=10/wall<=30.")
with (ROOT/"EXTERNAL_COST.json").open("x") as f:
    json.dump(result,f,sort_keys=True,indent=2)
    f.write("\n")
print(json.dumps(result,sort_keys=True),flush=True)
sys.exit(0 if completed and within_budget else 1)
