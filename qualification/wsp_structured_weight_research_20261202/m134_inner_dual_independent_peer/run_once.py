"""Create-only external waited owner for the independent stored-certificate audit."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
protocol = root / "PROTOCOL_FROZEN.json"
raw = protocol.read_bytes()
plan = json.loads(raw)
assert plan["status"] == "FROZEN_ROOT_INDEPENDENT_CHECK"
assert hashlib.sha256((root/"verify.py").read_bytes()).hexdigest() == plan["source"]["sha256"]
assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == plan["owner"]["sha256"]
assert not Path(plan["output"]).exists()
out = root/"owner_v1"
out.mkdir(exist_ok=False)
started, owner_start = time.monotonic(), time.process_time()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
expired = False
with (out/"STDOUT.raw").open("xb") as stdout, (out/"STDERR.raw").open("xb") as stderr:
    child = subprocess.Popen([sys.executable, str(root/"verify.py"), str(protocol), hashlib.sha256(raw).hexdigest()],
                             cwd=root, start_new_session=True, stdout=stdout, stderr=stderr)
    try:
        child.wait(timeout=30)
    except subprocess.TimeoutExpired:
        expired = True
        os.killpg(child.pid, signal.SIGKILL)
        child.wait(timeout=5)
after = resource.getrusage(resource.RUSAGE_CHILDREN)
child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
owner_cpu = time.process_time()-owner_start
wall = time.monotonic()-started
actual = Path(plan["output"])
result_file = actual/"RESULT.json"
try:
    complete = (child.returncode == 0 and not expired and not (actual/"FAILURE.json").exists() and
                (actual/"COMPLETE_COST.json").is_file() and result_file.is_file() and
                json.loads(result_file.read_bytes())["status"] == "PASS_INDEPENDENT_EXACT_CERTIFICATES")
except Exception:
    complete = False
within = child_cpu+owner_cpu <= 10 and wall <= 30
receipt = dict(status="COMPLETE_PASS_WITHIN_BUDGET" if complete and within else "FAILED_OR_OVER_BUDGET",
               exit_code=child.returncode, external_timeout=expired, child_reaped=True,
               child_CPU_seconds=child_cpu, owner_CPU_seconds=owner_cpu, combined_CPU_seconds=child_cpu+owner_cpu,
               wall_seconds=wall, complete=complete, within_budget=within,
               protocol_sha256=hashlib.sha256(raw).hexdigest(), source=plan["source"],
               cost_scope="Complete waited child plus owner through receipt construction, excluding final owner write.")
with (out/"EXTERNAL_COST.json").open("x") as stream:
    json.dump(receipt, stream, sort_keys=True, indent=2)
    stream.write("\n")
print(json.dumps(receipt, sort_keys=True), flush=True)
sys.exit(0 if complete and within else 1)
