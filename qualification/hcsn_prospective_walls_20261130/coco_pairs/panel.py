"""One finite research run. Wait for exact source validation, then fit and seal all arms."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
from binding import binding,validate
from prepare_split import prepare
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent;work=ROOT/'working';env={**os.environ,'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
t0=time.monotonic()
while not (ROOT/'source.json').is_file():
    failed=work/'unavailable.json'
    if failed.is_file() and json.loads(failed.read_text()):raise RuntimeError('official inputs pending; rerun source retrieval before fitting')
    if time.monotonic()-t0>7200:raise RuntimeError('source wait expired')
    time.sleep(10)

prepare()
expected=binding()

def one(line):
    seed,order,cpu=line
    for arm in order:
        path=work/f'{arm}-{seed}';path.mkdir(exist_ok=True);seal=path/'seal.json';checkpoint=path/'selected.pt'
        if seal.exists() and checkpoint.exists():
            validate(path,arm,seed,expected);continue
        cmd=[sys.executable,str(ROOT/'fit.py'),arm,str(seed)];
        if sys.platform.startswith('linux'):cmd=['taskset','-c',str(cpu),*cmd]
        started=time.perf_counter()
        with (path/'train.log').open('ab') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,check=True)
        (path/'cold_time.json').write_text(json.dumps(dict(full_fit_process_seconds=time.perf_counter()-started,cpu=cpu))+'\n')
        print('sealed',arm,seed,flush=True)

cpus=sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else [0,1,2];cpus=cpus[-3:]
plan=[(17,('price','lif','transformer','price_off'),cpus[0]),(41,('transformer','price_off','price','lif'),cpus[1]),(73,('lif','price','price_off','transformer'),cpus[2])]
with ThreadPoolExecutor(3) as pool:list(pool.map(one,plan))
subprocess.run([sys.executable,str(ROOT/'score.py')],env=env,check=True)
print('sealed and evaluated all 12 fits',flush=True)
