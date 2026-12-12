"""One bounded independent certificate check; full wait4 plus owner CPU."""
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
assert plan['status'] == 'FROZEN_AFTER_STATIC_PEER'
for key in ('source','owner_source'):
    p = plan[key]; b = Path(p['path']).read_bytes()
    assert len(b) == p['bytes'] and hashlib.sha256(b).hexdigest() == p['sha256']
assert not Path(plan['output']).exists() and not (root/'EXTERNAL_COST.json').exists()
wall0 = time.monotonic()


def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(19,20))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


timed_out = False
with (root/'STDOUT.raw').open('xb') as stdout, (root/'STDERR.raw').open('xb') as stderr:
    proc = subprocess.Popen([sys.executable,str(root/'verify.py'),str(root/'PROTOCOL_FROZEN.json'),
         hashlib.sha256(raw).hexdigest()],stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
         start_new_session=True,preexec_fn=limits)
    while True:
        pid,status,usage = os.wait4(proc.pid,os.WNOHANG)
        if pid:
            break
        if time.monotonic()-wall0 >= 30:
            timed_out = True; os.killpg(proc.pid,signal.SIGKILL)
            pid,status,usage = os.wait4(proc.pid,0); break
        time.sleep(.03)
    code = os.waitstatus_to_exitcode(status); proc.returncode = code
out = Path(plan['output'])
complete = False; parse_error = None
try:
    result = json.loads((out/'RESULT.json').read_bytes())
    cost = json.loads((out/'COMPLETE_COST.json').read_bytes())
    complete = (code == 0 and not timed_out and not (out/'FAILURE.json').exists()
        and result['status'] == 'PASS_INDEPENDENT_ORIGINAL_DATA_WINNER5'
        and result['protocol_sha256'] == hashlib.sha256(raw).hexdigest() and result['source'] == plan['source']
        and result['work'] == cost['work'] and result['work']['rebuilt_rows'] == 2730
        and result['work']['exact_stored_oracle_equations'] == result['work']['exact_stored_current_equations'] == 8688)
except (OSError,ValueError,KeyError,TypeError) as exc:
    parse_error = {'type':type(exc).__name__,'message':str(exc)}
child_cpu = usage.ru_utime+usage.ru_stime
own = resource.getrusage(resource.RUSAGE_SELF); owner_cpu = own.ru_utime+own.ru_stime
wall = time.monotonic()-wall0
within = child_cpu+owner_cpu <= 20 and wall <= 30
receipt = {'status':'COMPLETE_WITHIN_BUDGET' if complete and within else 'FAILED_OR_OVER_BUDGET_RETAINED',
    'complete':complete,'within_budget':within,'exit_code':code,'timed_out':timed_out,'parse_error':parse_error,
    'waited_child_CPU_seconds':child_cpu,'owner_full_CPU_seconds_before_receipt':owner_cpu,
    'combined_CPU_seconds_before_receipt':child_cpu+owner_cpu,'wall_seconds':wall,
    'maxrss_KiB':usage.ru_maxrss,'protocol_sha256':hashlib.sha256(raw).hexdigest(),
    'source_sha256':plan['source']['sha256'],'attempts':1,'automatic_retry':False,
    'measurement_boundary':'Full waited child and full-process owner CPU through receipt snapshot; wall measures execution after input/source precheck, not full owner startup. Later receipt serialization/exit excluded explicitly.'}
with (root/'EXTERNAL_COST.json').open('x') as handle:
    json.dump(receipt,handle,indent=2,sort_keys=True);handle.write('\n')
print(json.dumps(receipt),flush=True)
raise SystemExit(0 if complete and within else 1)
