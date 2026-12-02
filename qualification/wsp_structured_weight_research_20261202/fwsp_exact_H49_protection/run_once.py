"""One waited modular-rank audit; fixed review gate, clocks and no retries."""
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
PROTOCOL = ROOT/'PROTOCOL_FROZEN.json'
plan = json.loads(PROTOCOL.read_text())
assert plan['status'] == 'FROZEN_AFTER_PARENT_REVIEW'
for name in ['source','independent_verifier','runner']:
    record=plan[name];data=Path(record['path']).read_bytes()
    assert len(data)==record['bytes'] and hashlib.sha256(data).hexdigest()==record['sha256']
assert not (ROOT/'actual_v1').exists() and not (ROOT/'EXTERNAL_COST.json').exists()
start=time.monotonic();timed_out=False
with (ROOT/'stdout.txt').open('xb') as out,(ROOT/'stderr.txt').open('xb') as err:
    child=subprocess.Popen([sys.executable,str(ROOT/'rank_audit.py'),str(PROTOCOL)],
        cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
    while True:
        pid,status,usage=os.wait4(child.pid,os.WNOHANG)
        if pid:break
        if time.monotonic()-start>=35:
            timed_out=True;os.killpg(child.pid,signal.SIGKILL)
            pid,status,usage=os.wait4(child.pid,0);break
        time.sleep(.05)
    code=os.waitstatus_to_exitcode(status);child.returncode=code
actual=ROOT/'actual_v1';result_file=actual/'RESULT.json';complete_cost=actual/'COMPLETE_COST.json'
failure=actual/'FAILURE.json';read_error=None
try:
    result_pass=result_file.is_file() and json.loads(result_file.read_text()).get('status')=='PASS'
except (OSError,ValueError,TypeError) as error:
    result_pass=False;read_error=type(error).__name__+': '+str(error)
waited_cpu=usage.ru_utime+usage.ru_stime;wall=time.monotonic()-start
completed=code==0 and result_pass and complete_cost.is_file() and not failure.exists()
clocks=waited_cpu<=10 and wall<=30
owner=resource.getrusage(resource.RUSAGE_SELF);owner_cpu=owner.ru_utime+owner.ru_stime
record={'status':'COMPLETE_PASS_WITHIN_BUDGET' if completed and clocks else ('COMPLETE_PASS_OVER_BUDGET' if completed else 'FAILED_OR_INCOMPLETE'),
    'returncode':code,'outer_watchdog_fired':timed_out,'child_result_PASS':result_pass,
    'child_complete_cost_present':complete_cost.is_file(),'child_failure_present':failure.exists(),
    'child_result_read_error':read_error,'complete':completed,'within_budget':completed and clocks,
    'clock_limits_satisfied':clocks,'waited_user_cpu_seconds':usage.ru_utime,
    'waited_system_cpu_seconds':usage.ru_stime,'waited_total_cpu_seconds':waited_cpu,
    'wall_seconds':wall,'maximum_rss_kib':usage.ru_maxrss,
    'owner_CPU_seconds_before_receipt_write':owner_cpu,
    'family_CPU_seconds_through_child_completion':waited_cpu+owner_cpu,
    'source_sha256':plan['source']['sha256'],
    'independent_verifier_sha256':plan['independent_verifier']['sha256'],
    'frozen_protocol_sha256':hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
    'wrapper_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'scope':'Complete one algebraic audit including final outputs. Owner CPU separately recorded before receipt write. Success within-budget requires complete PASS/noFAILURE/exit0 and childCPU<=10/wall<=30;35wall external watchdog is not the acceptance budget.'}
with (ROOT/'EXTERNAL_COST.json').open('x') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(record,sort_keys=True),flush=True)
sys.exit(0 if completed and clocks else 1)
