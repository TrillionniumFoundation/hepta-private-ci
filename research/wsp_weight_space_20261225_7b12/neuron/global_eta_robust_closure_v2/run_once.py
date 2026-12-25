"""Single bounded saved-evidence audit; never dispatch a pricing oracle."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

BASE=Path(__file__).resolve().parent


def main():
    assert __debug__ and not (BASE/'RUN_INTENT.json').exists()
    protocol=json.loads((BASE/'PROTOCOL.json').read_bytes())
    freeze=json.loads((BASE/'SOURCE_FREEZE.json').read_bytes())
    for name,expected in freeze['files'].items():
        raw=(BASE/name).read_bytes()
        assert len(raw)==expected['bytes'] and hashlib.sha256(raw).hexdigest()==expected['sha256']
    assert shutil.disk_usage(BASE).free>=64*1024**2
    intent={'request_id':protocol['request_id'],'source_freeze_sha256':hashlib.sha256((BASE/'SOURCE_FREEZE.json').read_bytes()).hexdigest(),
        'one_child_only':True,'automatic_retry':False,'actual_audit_dispatches':[0,1],
        'new_Actor':[0,0],'new_DP':[0,0],'new_worlds':[0,0],'new_gradients':[0,0],
        'started_at_unix':time.time(),'backend':'LOCAL_SINGLE_CORE_SAVED_ARITHMETIC_AUDIT'}
    with (BASE/'RUN_INTENT.json').open('x') as stream:
        json.dump(intent,stream,sort_keys=True,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    fd=os.open(BASE,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(15,20))
        resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
        resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
        if hasattr(os,'sched_getaffinity'):
            os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    started=time.perf_counter();answer={'request_id':protocol['request_id'],'actual_audit_dispatches':None,
        'audit_dispatch_bound':[0,1],
        'new_Actor':0,'new_DP':0,'new_worlds':0,'new_gradients':0,'scientific_completed':False}
    try:
        with (BASE/'stdout.log').open('xb') as out,(BASE/'stderr.log').open('xb') as err:
            proc=subprocess.run([sys.executable,str(BASE/'audit.py')],cwd=BASE,stdout=out,stderr=err,
                timeout=30,check=False,preexec_fn=limits,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
        answer['actual_audit_dispatches']=1
        answer['audit_dispatch_bound']=[1,1]
        answer['returncode']=proc.returncode
        if (BASE/'RESULT.json').exists() and (BASE/'SUMMARY.json').exists():
            raw=(BASE/'RESULT.json').read_bytes()
            assert raw==(BASE/'SUMMARY.json').read_bytes()
            result=json.loads(raw)
            answer['scientific_completed']=proc.returncode==0 and result['completed'] is True
            answer['result_pin']={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    except BaseException as error:
        answer['outer_failure_type']=type(error).__name__
        answer['unfinished_audit_work']='UNKNOWN'
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    answer['whole_child_CPU_seconds']=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    answer['whole_child_wall_seconds']=time.perf_counter()-started
    with (BASE/'EXECUTION_RECEIPT.json').open('x') as stream:
        json.dump(answer,stream,sort_keys=True,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    print(json.dumps(answer))
    return 0 if answer['scientific_completed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
