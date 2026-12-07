"""Finite, exclusive CPU supervision for the two predeclared certificate phases."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')


def restrict():
    resource.setrlimit(resource.RLIMIT_CPU,(45,45))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    if hasattr(os,'sched_setaffinity'):
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<19:
        os.nice(19-os.nice(0))


def main():
    root=Path(sys.argv[1]).resolve(); expected=sys.argv[2]; phase=sys.argv[3]
    assert phase in ('certify','verify')
    raw=(root/'PLAN.json').read_bytes(); assert sha(raw)==expected
    plan=json.loads(raw)
    for name,pin in plan['sources'].items():
        assert sha((root/name).read_bytes())==pin
    receipt_path=root/(phase.upper()+'_EXECUTION_RECEIPT.json')
    marker=root/(phase.upper()+'_LAUNCH.json')
    save(marker,{'plan_sha256':expected,'phase':phase,'started_ns':time.time_ns(),'do_not_rerun':True})
    cmd=[sys.executable,str(root/(phase+'.py')),str(root),expected]
    if phase=='verify':
        pins={}
        for name in ('RESULT.json','WITNESS.json','CONTROL_RESULT.json','STARTED.json'):
            value=(root/'output'/name).read_bytes()
            pins[name]={'bytes':len(value),'sha256':sha(value)}
        binding={'plan_sha256':expected,'outputs':pins,'created_ns':time.time_ns()}
        save(root/'VERIFY_BINDING.json',binding)
        cmd.append(sha((root/'VERIFY_BINDING.json').read_bytes()))
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    start=time.perf_counter()
    receipt={'phase':phase,'plan_sha256':expected,'argv':cmd,'timeout_seconds':60,
             'cpu_limit_seconds':45,'address_space_limit_bytes':1024**3,'logical_cpus':1,
             'execution_environment':'existing_cloud_executor_cpu_not_ROG_or_Colab',
             'new_cloud_allocation':False}
    try:
        run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,preexec_fn=restrict,timeout=60)
        (root/(phase.upper()+'.stdout')).write_bytes(run.stdout)
        (root/(phase.upper()+'.stderr')).write_bytes(run.stderr)
        receipt.update(status='succeeded' if run.returncode==0 else 'failed',returncode=run.returncode,
                       stdout_sha256=sha(run.stdout),stderr_sha256=sha(run.stderr),
                       stdout_bytes=len(run.stdout),stderr_bytes=len(run.stderr))
    except subprocess.TimeoutExpired as error:
        receipt.update(status='timed_out',error=str(error))
    finally:
        receipt['wall_seconds']=time.perf_counter()-start
        save(receipt_path,receipt)
    print(json.dumps(receipt,sort_keys=True))
    if receipt['status']!='succeeded':
        raise SystemExit(2)


if __name__=='__main__':
    main()
