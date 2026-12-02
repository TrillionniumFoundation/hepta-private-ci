"""One waited exact certificate with retained failures and final complete cost gate."""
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
raw = (root / 'PROTOCOL_FROZEN.json').read_bytes()
plan = json.loads(raw)
assert plan['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW'
for name in ('source', 'rounding_source', 'owner_source', 'math', 'math_peer'):
    pin = plan['files'][name]
    data = Path(pin['path']).read_bytes()
    assert len(data) == pin['bytes'] and hashlib.sha256(data).hexdigest() == pin['sha256']
assert not Path(plan['output']).exists() and not (root / 'EXTERNAL_COST.json').exists()
owner_start, wall_start = time.process_time(), time.monotonic()


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


timed_out = False
with (root / 'STDOUT.raw').open('xb') as stdout, (root / 'STDERR.raw').open('xb') as stderr:
    process = subprocess.Popen([sys.executable, str(root / 'certify.py'),
                               str(root / 'PROTOCOL_FROZEN.json'), hashlib.sha256(raw).hexdigest()],
                              stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                              start_new_session=True, preexec_fn=limits)
    while True:
        pid, status, usage = os.wait4(process.pid, os.WNOHANG)
        if pid:
            break
        if time.monotonic() - wall_start >= 35:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            pid, status, usage = os.wait4(process.pid, 0)
            break
        time.sleep(.05)
    code = os.waitstatus_to_exitcode(status)
    process.returncode = code
out = Path(plan['output'])
result_file = out / 'RESULT.json'
complete = code == 0 and result_file.is_file() and (out / 'COMPLETE_COST.json').is_file() and not (out / 'FAILURE.json').exists()
if complete:
    result = json.loads(result_file.read_bytes())
    complete = result['status'] == 'COMPLETE' and result['protocol_sha256'] == hashlib.sha256(raw).hexdigest()
cpu, wall = usage.ru_utime + usage.ru_stime, time.monotonic() - wall_start
within = cpu <= 10 and wall <= 30
full_owner = resource.getrusage(resource.RUSAGE_SELF)
full_owner_cpu = full_owner.ru_utime + full_owner.ru_stime
receipt = {'schema': 'hepta.act.stored-matrix-bridge.owner.v1',
           'status': 'COMPLETE_WITHIN_BUDGET' if complete and within else 'FAILED_OR_OVER_BUDGET',
           'complete': complete, 'within_budget': within, 'exit_code': code,
           'outer_watchdog_fired': timed_out, 'waited_child_cpu_seconds': cpu,
           'wall_seconds': wall, 'owner_CPU_seconds_full_process_before_receipt_write': full_owner_cpu,
           'owner_CPU_seconds_postvalidation_phase': time.process_time()-owner_start,
           'combined_CPU_seconds_before_receipt_write': cpu + full_owner_cpu,
           'child_maxrss_kib': usage.ru_maxrss, 'protocol_sha256': hashlib.sha256(raw).hexdigest(),
           'source_sha256': plan['files']['source']['sha256'], 'automatic_retry': False,
           'model_calls': 0, 'scope': 'One complete exact certificate; a complete INCONCLUSIVE certificate remains a valid measured result.'}
with (root / 'EXTERNAL_COST.json').open('x') as stream:
    json.dump(receipt, stream, indent=2, sort_keys=True)
    stream.write('\n')
print(json.dumps(receipt, sort_keys=True), flush=True)
raise SystemExit(0 if complete and within else 1)
