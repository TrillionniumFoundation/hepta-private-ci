import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path('/workspace/scratch/222d543d0b06')
EVIDENCE = ROOT / 't8-primary-execution-1'
ATTEMPT = ROOT / 't8-primary-attempt-1'
SOURCE = ROOT / 't8-recovery/source/t8'
FREEZE = '60366fd8c451991e185c54c8b2bdc4eb9c125439'
LOCK = '04d99f3b5edf6d5a0b599ecf179c6f3e8fd0d358bb8b84e0d1c540d3a8f3deb2'
assert hashlib.sha256((SOURCE/'SOURCE_LOCK.json').read_bytes()).hexdigest()==LOCK
assert not ATTEMPT.exists()
EVIDENCE.mkdir(exist_ok=False)
argv=[sys.executable,'-B',str(SOURCE/'run_bounded.py'),str(ATTEMPT),'--freeze-commit',FREEZE]
plan={'schema':'hepta.cell.T8.primary-supervisor.v1','attempt_id':'222d-T8-primary-1',
      'freeze_commit':FREEZE,'source_lock_sha256':LOCK,'argv':argv,'timeout_seconds':360,
      'scientific_attempts':1,'retry':False,'execution_mode':'local-bounded',
      'started_at_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'cost_scope':'From immediately before plan persistence through launcher exit, child log-stream close and launcher report persistence. Final supervisor record/archiving is separately outside this prefix.'}
cpu_start=time.process_time()
wall_start=time.perf_counter()
usage_start=resource.getrusage(resource.RUSAGE_CHILDREN)
(EVIDENCE/'PLAN.json').write_text(json.dumps(plan,indent=2,sort_keys=True)+'\n')
timed_out=False
with (EVIDENCE/'launcher.stdout').open('xb') as out,(EVIDENCE/'launcher.stderr').open('xb') as err:
    proc=subprocess.Popen(argv,cwd=ROOT,stdout=out,stderr=err,start_new_session=True)
    try:
        code=proc.wait(timeout=360)
    except subprocess.TimeoutExpired:
        timed_out=True
        os.killpg(proc.pid,signal.SIGTERM)
        try:
            code=proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL)
            code=proc.wait()
usage_end=resource.getrusage(resource.RUSAGE_CHILDREN)
record={**plan,'exit_code':code,'timeout':timed_out,'wall_seconds':time.perf_counter()-wall_start,
        'supervisor_cpu_seconds':time.process_time()-cpu_start,
        'children_user_system_cpu_seconds':usage_end.ru_utime+usage_end.ru_stime-usage_start.ru_utime-usage_start.ru_stime,
        'max_child_RSS_kib':usage_end.ru_maxrss,
        'finished_at_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'inner_execution_record_exists':(ATTEMPT/'EXECUTION.json').is_file(),
        'result_exists':(ATTEMPT/'results/RESULT.json').is_file(),
        'source_lock_unchanged':hashlib.sha256((SOURCE/'SOURCE_LOCK.json').read_bytes()).hexdigest()==LOCK}
(EVIDENCE/'EXECUTION.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
print(json.dumps(record,sort_keys=True))
raise SystemExit(0 if code==0 and not timed_out and record['result_exists'] and record['source_lock_unchanged'] else 1)
