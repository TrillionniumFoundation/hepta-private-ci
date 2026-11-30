"""Benchmark pairs with common CPU affinity and alternating route order."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
env=dict(os.environ,OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1")
if hasattr(os,"sched_getaffinity"):
    cpu=min(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpu})
else:cpu=None
timers=[]
for seed,methods in ((17,("em","adam")),(41,("adam","em")),(73,("em","adam"))):
    for method in methods:
        t=time.perf_counter()
        subprocess.run([sys.executable,str(HERE/"train.py"),sys.argv[1],method,str(seed),str(HERE/"records")],
                       env=env,check=True)
        timers.append(dict(seed=seed,method=method,core=cpu,cold_seconds=time.perf_counter()-t))
        (HERE/"cold.json").write_text(json.dumps(timers,indent=2)+"\n")
