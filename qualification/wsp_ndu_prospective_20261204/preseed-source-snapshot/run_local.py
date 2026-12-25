"""Bounded serial local stage; every child is waited and receipts retain failures."""
if not __debug__:
    raise RuntimeError('Assertions are required; optimized Python is not supported.')

import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
stage = sys.argv[1]
assert stage in ('preseed','generate','evaluate')
limits = {'preseed':7,'generate':4,'evaluate':26}
path = ROOT/('RUN_'+stage+'.json')
assert not path.exists()
environment = dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
    NUMEXPR_NUM_THREADS='1',BLIS_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')


def child_limit():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    cap = limits[stage];resource.setrlimit(resource.RLIMIT_CPU,(cap-1,cap))
    resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))


args = [sys.executable,str(ROOT/('generate.py' if stage == 'generate' else 'evaluate.py'))]
if stage == 'preseed':args.append('--preseed-fixture')
started = time.perf_counter()
process = subprocess.Popen(args,cwd=ROOT,env=environment,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
    preexec_fn=child_limit,start_new_session=True)
resource.setrlimit(resource.RLIMIT_CPU,(1,2))
timeout = False
try:out,err = process.communicate(timeout=45)
except subprocess.TimeoutExpired:
    timeout = True;os.killpg(process.pid,signal.SIGKILL);out,err = process.communicate()
(ROOT/('RUN_'+stage+'.stdout')).write_bytes(out);(ROOT/('RUN_'+stage+'.stderr')).write_bytes(err)
own = resource.getrusage(resource.RUSAGE_SELF);child = resource.getrusage(resource.RUSAGE_CHILDREN)
receipt = {'stage':stage,'exit_code':process.returncode,'timeout':timeout,
    'wall_seconds':time.perf_counter()-started,'child_cpu_seconds':child.ru_utime+child.ru_stime,
    'parent_cpu_seconds_before_final_receipt':own.ru_utime+own.ru_stime,
    'aggregate_hard_cpu_bound_seconds':limits[stage]+2,'new_optimizer_steps':0}
with path.open('x') as file:json.dump(receipt,file,sort_keys=True,indent=2);file.write('\n')
print(json.dumps(receipt,sort_keys=True))
if process.returncode:sys.exit(1)
