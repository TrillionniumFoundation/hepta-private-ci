#!/usr/bin/env python3
"""Exclusive dispatch and hard wall supervision; called only after final review."""
import argparse,datetime,json,os,resource,signal,subprocess,sys,time
from pathlib import Path
from event_io import need,read_json,write_json
from validation_support import identity

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--request-sha',required=True);args=ap.parse_args()
    public=Path(__file__).resolve().parent;event=public.parent;private=event/'private'
    path=private/'preparation/EXECUTION_REQUEST.private.json'
    need(identity(path)['sha256']==args.request_sha,'Prepared execution request bytes')
    req=read_json(path);protocol=read_json(public/'PROTOCOL.json')
    need(req['execution_key']==protocol['unique_execution_key'],'Prepared unique execution key')
    need(req['wall_limit_seconds']==protocol['wall_limit_seconds']==540,'Frozen hard wall cap')
    need(req['science_has_not_started_at_preparation'] is True,'Preparation-only request')
    need(identity(public/'PROTOCOL.json')['sha256']==req['protocol_sha256'],'Protocol still frozen')
    need(identity(public/'SOURCE_FREEZE.json')['sha256']==req['source_freeze_sha256'],'Source freeze still frozen')
    need(req['command'][0]==sys.executable and req['command'][1]==str(public/'run_quantization_lp.py'),'Only this original prepared driver')
    need(not (private/'RUN_STARTED.private.json').exists(),'No prior scientific invocation')
    write_json(private/'DISPATCH_INTENT.private.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'request_sha256':args.request_sha,'execution_key':req['execution_key'],'supervisor_pid':os.getpid(),
      'single_dispatch':True,'child_hard_wall_seconds':540})
    env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1'
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[key]='1'
    start=time.perf_counter();cpu=time.process_time();prior=resource.getrusage(resource.RUSAGE_CHILDREN)
    timed_out=False;child=None
    with (private/'PROCESS_OUTPUT.private.log').open('xb') as log:
        child=subprocess.Popen(req['command'],cwd=str(event),stdout=log,stderr=subprocess.STDOUT,env=env,start_new_session=True)
        try:code=child.wait(timeout=540)
        except subprocess.TimeoutExpired:
            timed_out=True;os.killpg(child.pid,signal.SIGKILL);code=child.wait(timeout=10)
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    record={'schema':'hepta.q147-quantization-lp.process-terminal.v1','execution_key':req['execution_key'],
      'child_pid':child.pid,'exit_code':code,'hard_wall_timeout':timed_out,'supervisor_wall_seconds':time.perf_counter()-start,
      'supervisor_CPU_seconds':time.process_time()-cpu,
      'waited_child_CPU_seconds':usage.ru_utime+usage.ru_stime-prior.ru_utime-prior.ru_stime,
      'scientific_RESULT_exists':(public/'RESULT.json').exists(),'RUN_STARTED_exists':(private/'RUN_STARTED.private.json').exists(),
      'wall_contains_child_not_additive_to_main_runtime':True,'no_restart':True}
    if (public/'RESULT.json').exists():record['RESULT_identity']=identity(public/'RESULT.json')
    write_json(private/'PROCESS_TERMINAL.private.json',record)
    print(json.dumps(record,sort_keys=True),flush=True)
    return 2 if timed_out else code

if __name__=='__main__':raise SystemExit(main())
