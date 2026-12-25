"""Execute one authorized frozen argv; preserve separate wall/CPU/RSS receipts."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time
import traceback

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def json_new(path,value):
    with Path(path).open('x',encoding='utf-8') as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n');f.flush();os.fsync(f.fileno())
    d=os.open(str(Path(path).parent),os.O_RDONLY)
    try:os.fsync(d)
    finally:os.close(d)

def main(args):
    started=time.perf_counter()
    if not re.fullmatch(r'[0-9a-f]{64}',args.plan_sha256) or sha(args.plan)!=args.plan_sha256:
        raise ValueError('frozen execution plan SHA mismatch')
    plan=json.loads(Path(args.plan).read_text())
    if plan.get('schema')!='pft.frozen-confirmation.execution-plan.v1' or plan.get('ready_for_authorized_execution') is not True:
        raise ValueError('draft or unknown execution plan cannot run')
    if plan.get('execution_wrapper_sha256')!=sha(__file__):
        raise ValueError('execution wrapper identity mismatch')
    command=plan['scientific_command'];pins=plan['immutable_inputs_sha256']
    if not isinstance(command,list) or not command or any(not isinstance(v,str) or 'UNRESOLVED' in v for v in command):
        raise ValueError('scientific argv is not fully resolved')
    if not pins or any(not Path(p).is_absolute() or not re.fullmatch(r'[0-9a-f]{64}',v) for p,v in pins.items()):
        raise ValueError('input pins must contain absolute paths and SHA256 values')
    if any(os.environ.get(k)!=v for k,v in plan['environment'].items()) or str(Path.cwd())!=plan['cwd']:
        raise ValueError('execution environment or cwd differs from the plan')
    if any(Path(n).name!=n for n in plan['required_final_artifacts']):
        raise ValueError('final artifact names must be basenames')
    out=Path(args.receipt_dir);out.mkdir(parents=True,exist_ok=False)
    json_new(out/'EXECUTION_STARTED.json',{'plan':plan,'plan_sha256':args.plan_sha256,
        'wrapper_sha256':sha(__file__),'started_utc':now(),'scope':'One exact argv; no automatic replay.'})
    before={};after={};post_errors={};failure=None;exit_code=None
    launch_attempted=False;process_started=False;child_wall=None;precheck_wall=None
    usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        pre_tick=time.perf_counter()
        if Path(plan['scientific_output_directory']).exists():
            raise FileExistsError('scientific output directory must be absent')
        for path,expected in pins.items():
            before[path]=sha(path)
            if before[path]!=expected:raise ValueError('prerequisite SHA mismatch: '+path)
        precheck_wall=time.perf_counter()-pre_tick
        json_new(out/'PRECHECK.json',{'passed':True,'pins':before,'precheck_seconds':precheck_wall,
            'scientific_output_absent':True,'completed_utc':now()})
        child_tick=time.perf_counter()
        with (out/'worker.stdout').open('xb',buffering=0) as log, (out/'worker.stderr').open('xb',buffering=0) as err:
            launch_attempted=True
            with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=err) as child:
                process_started=True
                for line in iter(child.stdout.readline,b''):
                    log.write(line);sys.stdout.buffer.write(line);sys.stdout.buffer.flush()
                child.stdout.close();exit_code=child.wait()
        child_wall=time.perf_counter()-child_tick
    except BaseException as error:
        failure={'exception_type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
        if process_started and child_wall is None:child_wall=time.perf_counter()-child_tick
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    post_tick=time.perf_counter()
    for path in pins:
        try:after[path]=sha(path)
        except BaseException as error:post_errors[path]=type(error).__name__+': '+str(error)
    outputs={}
    for name in plan['required_final_artifacts']:
        p=Path(plan['scientific_output_directory'])/name
        outputs[name]={'present':p.is_file(),'sha256':sha(p) if p.is_file() else None,'bytes':p.stat().st_size if p.is_file() else None}
    postcheck_wall=time.perf_counter()-post_tick
    unchanged=not post_errors and before==pins and after==pins
    success=exit_code==0 and failure is None and unchanged and all(v['present'] for v in outputs.values())
    logs={n:{'present':(out/n).is_file(),'sha256':sha(out/n) if (out/n).is_file() else None,
        'bytes':(out/n).stat().st_size if (out/n).is_file() else None} for n in ['worker.stdout','worker.stderr']}
    receipt={'schema':'pft.frozen-confirmation.execution-receipt.v1','phase':plan['phase'],
        'plan':plan,'plan_sha256':args.plan_sha256,'execution_wrapper_sha256':sha(__file__),
        'successful':success,'process_start_attempted':launch_attempted,'process_started':process_started,
        'exit_code':exit_code,'failure':failure,'source_and_inputs_unchanged':unchanged,
        'pins_before':before,'pins_after':after,'postcheck_errors':post_errors,
        'precheck_seconds':precheck_wall,'child_wall_seconds':child_wall,'postcheck_seconds':postcheck_wall,
        'child_cpu_user_seconds':usage.ru_utime-usage_before.ru_utime,
        'child_cpu_system_seconds':usage.ru_stime-usage_before.ru_stime,
        'maximum_child_rss_kib':usage.ru_maxrss,'final_artifacts':outputs,'logs':logs,
        'wrapper_wall_seconds_through_receipt_construction':time.perf_counter()-started,'finished_utc':now(),
        'cost_scope':'Child startup/import/scientific stage/output serialization are included in child wall. Plan checks, prerequisite/postcheck hashing and receipt publication are separate. Receipt serialization follows the wrapper wall measurement.',
        'interruption_scope':'Supervisor termination may leave only start/precheck/partial logs. Missing terminal receipt is incomplete/unknown, never permission to replay under a fresh identity.'}
    json_new(out/'EXECUTION_RECEIPT.json',receipt)
    print(json.dumps({'phase':plan['phase'],'successful':success,'exit_code':exit_code,
        'execution_receipt_sha256':sha(out/'EXECUTION_RECEIPT.json'),'child_wall_seconds':child_wall},sort_keys=True),flush=True)
    if not success:raise SystemExit(exit_code if isinstance(exit_code,int) and exit_code>0 else 2)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['plan','plan-sha256','receipt-dir']:parser.add_argument('--'+name,required=True)
    main(parser.parse_args())
