"""Bounded single audit invocation; output only in this directory."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

R=Path(__file__).resolve().parent

def bounds():
    os.nice(19)
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(45,45))
    cpus=os.sched_getaffinity(0)
    os.sched_setaffinity(0,{min(cpus)})

def main():
    plan=(R/'PLAN.json').read_bytes()
    rec={'schema':'fixed64-independent-aggregate-execution-v1','plan_sha256':hashlib.sha256(plan).hexdigest(),
         'started_utc':datetime.now(timezone.utc).isoformat(),'provider':'existing cloud executor local CPU',
         'new_entropy':0,'new_forwards':0,'new_native_calls':0,'new_fits':0,'supervisor_wall_limit_seconds':60}
    with (R/'LAUNCH.json').open('x') as f:json.dump(rec,f,indent=2);f.write('\n')
    start=time.perf_counter()
    try:
        with (R/'stdout.log').open('xb') as out,(R/'stderr.log').open('xb') as err:
            p=subprocess.run([sys.executable,str(R/'audit.py')],cwd=R,stdout=out,stderr=err,timeout=60,preexec_fn=bounds)
        rec.update(exit_code=p.returncode,status='succeeded' if p.returncode==0 else 'failed')
    except Exception as e:
        rec.update(status='supervisor_error',error=repr(e))
    rec.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-start)
    for name in ['stdout.log','stderr.log','output/RESULT.json']:
        p=R/name
        if p.exists():
            b=p.read_bytes();rec[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    with (R/'EXECUTION_RECEIPT.json').open('x') as f:json.dump(rec,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps(rec,sort_keys=True))

if __name__=='__main__':main()
