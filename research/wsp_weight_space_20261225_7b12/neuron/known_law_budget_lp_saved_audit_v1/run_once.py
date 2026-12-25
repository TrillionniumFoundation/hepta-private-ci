"""One bounded saved-evidence audit; does not dispatch an LP or model."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time


def save(path,value):
    body=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def interrupted(number,frame):raise TimeoutError('FROZEN_AUDIT_RESOURCE')


def main():
    root=Path(__file__).resolve().parent;expected,study=sys.argv[1],Path(sys.argv[2]).resolve()
    raw=(root/'SOURCE_FREEZE.json').read_bytes();assert hashlib.sha256(raw).hexdigest()==expected
    for item in json.loads(raw)['files']:
        b=(root/item['file']).read_bytes();assert len(b)==item['bytes'] and hashlib.sha256(b).hexdigest()==item['sha256']
    assert sys.flags.optimize==0
    out=root/'run';out.mkdir(exist_ok=False)
    save(out/'RUN_INTENT.json',{'source_freeze_sha256':expected,'new_solver_DP_model_calls':0,
                              'audit_calls_interval':[0,1],'state_action_residuals_interval':[0,11624]})
    resource.setrlimit(resource.RLIMIT_CPU,(20,25));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGXCPU,interrupted);signal.signal(signal.SIGALRM,interrupted);signal.alarm(30)
    c,w=time.process_time(),time.perf_counter();result={'completed':False,'new_solver_DP_model_calls':0}
    try:
        import audit
        result=audit.audit(study)
    except BaseException as error:
        result.update(failure={'type':type(error).__name__,'message':str(error)[:1000]},
                      audit_calls_interval=[0,1],state_action_residuals_interval=[0,11624])
    finally:
        signal.signal(signal.SIGXCPU,signal.SIG_IGN);signal.alarm(0)
        result.update(source_freeze_sha256=expected,full_audit_CPU_window=time.process_time()-c,
                      full_audit_wall_window=time.perf_counter()-w)
        save(out/'RESULT.json',result)
    print(json.dumps({k:result[k] for k in ('completed','full_audit_CPU_window','full_audit_wall_window')},sort_keys=True))
    return 0 if result['completed'] else 1


if __name__=='__main__':raise SystemExit(main())
