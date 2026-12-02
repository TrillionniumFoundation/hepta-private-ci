"""One exact attribution, with complete wait4 accounting and retained failure."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
raw = (root/'PROTOCOL_FROZEN.json').read_bytes()
plan = json.loads(raw)
assert plan['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW'
for name in ('source', 'owner_source', 'math'):
    pin = plan['files'][name]; data = Path(pin['path']).read_bytes()
    assert len(data) == pin['bytes'] and hashlib.sha256(data).hexdigest() == pin['sha256']
assert not Path(plan['output']).exists() and not (root/'EXTERNAL_COST.json').exists()
wall_start = time.monotonic()


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


timed_out = False
with (root/'STDOUT.raw').open('xb') as stdout, (root/'STDERR.raw').open('xb') as stderr:
    child = subprocess.Popen([sys.executable, str(root/'attribute.py'), str(root/'PROTOCOL_FROZEN.json'),
        hashlib.sha256(raw).hexdigest()], stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
        start_new_session=True, preexec_fn=limits)
    while True:
        pid, status, usage = os.wait4(child.pid, os.WNOHANG)
        if pid: break
        if time.monotonic()-wall_start >= 50:
            timed_out = True; os.killpg(child.pid, signal.SIGKILL)
            pid, status, usage = os.wait4(child.pid, 0); break
        time.sleep(.05)
    code = os.waitstatus_to_exitcode(status); child.returncode = code
out = Path(plan['output'])
complete = code == 0 and (out/'RESULT.json').is_file() and (out/'COMPLETE_COST.json').is_file() and not (out/'FAILURE.json').exists()
if complete:
    result = json.loads((out/'RESULT.json').read_bytes())
    complete = result['status'] == 'COMPLETE' and result['protocol_sha256'] == hashlib.sha256(raw).hexdigest()
cpu, wall = usage.ru_utime+usage.ru_stime, time.monotonic()-wall_start
within = cpu <= 20 and wall <= 45
own = resource.getrusage(resource.RUSAGE_SELF); owner_cpu = own.ru_utime+own.ru_stime
receipt = {'schema': 'hepta.act.input-attribution.owner.v1',
    'status': 'COMPLETE_WITHIN_BUDGET' if complete and within else 'FAILED_OR_OVER_BUDGET',
    'complete': complete, 'within_budget': within, 'exit_code': code, 'outer_watchdog_fired': timed_out,
    'waited_child_CPU_seconds': cpu, 'owner_CPU_seconds_full_process_before_receipt': owner_cpu,
    'combined_CPU_seconds_before_receipt': cpu+owner_cpu, 'wall_seconds': wall, 'child_maxrss_kib': usage.ru_maxrss,
    'protocol_sha256': hashlib.sha256(raw).hexdigest(), 'source_sha256': plan['files']['source']['sha256'],
    'automatic_retry': False, 'new_neural_graph_executions': 0,
    'note': 'Exact W1 algebra is counted separately; zero neural graph execution does not mean zero numerical work.'}
with (root/'EXTERNAL_COST.json').open('x') as handle:
    json.dump(receipt, handle, indent=2, sort_keys=True); handle.write('\n')
print(json.dumps(receipt, sort_keys=True), flush=True)
raise SystemExit(0 if complete and within else 1)
