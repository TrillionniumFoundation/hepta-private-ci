import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(45,45));resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<19:os.nice(19-os.nice(0))


def main():
    root=Path(sys.argv[1]).resolve();expected=sys.argv[2]
    raw=(root/'PLAN.json').read_bytes();assert hashlib.sha256(raw).hexdigest()==expected
    plan=json.loads(raw)
    for k,v in plan['sources'].items():assert hashlib.sha256((root/k).read_bytes()).hexdigest()==v
    with (root/'LAUNCH.json').open('x') as f:json.dump({'plan_sha256':expected,'started_ns':time.time_ns()},f)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    cmd=[sys.executable,str(root/'audit_independent.py'),str(root),expected]
    start=time.perf_counter();receipt={'argv':cmd,'plan_sha256':expected,'cpu_limit_seconds':45,'wall_limit_seconds':60,
        'address_space_limit_bytes':1024**3,'logical_cpus':1,'host':'existing_cloud_executor','cloud_allocation':False}
    try:
        result=subprocess.run(cmd,env=env,preexec_fn=limits,timeout=60,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        (root/'stdout.log').write_bytes(result.stdout);(root/'stderr.log').write_bytes(result.stderr)
        receipt.update(status='succeeded' if result.returncode==0 else 'failed',returncode=result.returncode,
                       stdout_sha256=hashlib.sha256(result.stdout).hexdigest(),stderr_sha256=hashlib.sha256(result.stderr).hexdigest())
    except subprocess.TimeoutExpired as error:receipt.update(status='timed_out',error=str(error))
    finally:
        receipt['wall_seconds']=time.perf_counter()-start
        with (root/'EXECUTION_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(receipt,sort_keys=True))
    if receipt['status']!='succeeded':raise SystemExit(2)


if __name__=='__main__':main()
