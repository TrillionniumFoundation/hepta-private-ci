"""Run each presealed gradient comparison once, preserving negative quality."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import traceback


def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def main():
    os.umask(0o077);root=Path(__file__).resolve().parent
    raw=(root/'RUN_PLAN.json').read_bytes();assert len(sys.argv)==2 and sha(raw)==sys.argv[1]
    plan=json.loads(raw);assert shutil.disk_usage(root).free>=1024**3
    for name,pin in plan['sources'].items():
        data=(root/name).read_bytes();assert len(data)==pin['bytes'] and sha(data)==pin['sha256']
    with (root/'RUN_STARTED.json').open('xb') as f:f.write(encoded({'plan_sha256':sha(raw)}));f.flush();os.fsync(f.fileno())
    report={'status':'RUNNING','plan_sha256':sha(raw),'methods':{},'new_fit_calls':0,'new_draws':0}
    start=time.monotonic()
    try:
        for method in ['fista','adam']:
            scope=root/method;pin=plan['method_plans'][method]
            assert sha((scope/'PLAN.json').read_bytes())==pin['sha256']
            stdout=(scope/'runner.stdout').open('xb');stderr=(scope/'runner.stderr').open('xb')
            owned=None
            try:
                owned=subprocess.Popen(['/usr/bin/python3','-B',str(root/'single_compare.py'),str(scope),pin['sha256']],
                    stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr)
                code=owned.wait(timeout=480)
            finally:
                if owned is not None and owned.poll() is None:
                    owned.terminate()
                    try:owned.wait(timeout=3)
                    except subprocess.TimeoutExpired:owned.kill();owned.wait(timeout=5)
                stdout.close();stderr.close()
            result_raw=(scope/'output/RESULT.json').read_bytes();result=json.loads(result_raw)
            report['methods'][method]={'exit_code':code,'result_bytes':len(result_raw),'result_sha256':sha(result_raw),
                'path':str(scope/'output/RESULT.json'),'status':result['status'],
                'native_calls':result['native_model_calls'],'value_guards_qualified':result.get('value_guards_qualified',False),
                'compiler_and_quality_qualified':result.get('native_quality_qualified',False)}
            print(json.dumps({'method':method,**report['methods'][method]}),flush=True)
            assert code==0 and result['status']=='COMPARISON_COMPLETED' and result['native_model_calls']==64
        report['status']='COMPLETE_BOTH_FINAL_CANDIDATES'
    except BaseException as error:report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())
    finally:
        try:
            assert (root/'RUN_PLAN.json').read_bytes()==raw
            for name,pin in plan['sources'].items():assert sha((root/name).read_bytes())==pin['sha256']
            for method,pin in plan['method_plans'].items():assert sha((root/method/'PLAN.json').read_bytes())==pin['sha256']
            report['source_and_plans_unchanged']=True
        except BaseException as error:report.update(status='FAILED_INPUT_RECHECK',identity_error=repr(error),source_and_plans_unchanged=False)
        report['wall_seconds']=time.monotonic()-start
        with (root/'RUN_RESULT.json').open('xb') as f:f.write(encoded(report));f.flush();os.fsync(f.fileno())
        print(json.dumps(report,sort_keys=True),flush=True)
    return 0 if report['status']=='COMPLETE_BOTH_FINAL_CANDIDATES' else 1


if __name__=='__main__':raise SystemExit(main())
