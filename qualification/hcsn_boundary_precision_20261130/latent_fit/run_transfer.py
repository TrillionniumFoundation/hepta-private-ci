"""Latin-square route order, sequential fresh processes, same individual CPU core."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

root=Path(__file__).resolve().parent
cpu=min(os.sched_getaffinity(0))
os.sched_setaffinity(0,{cpu})
env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
rows=[]
for i,(corpus,data) in enumerate(zip(("shakespeare","ptb"),sys.argv[1:])):
    for j,seed in enumerate((17,41,73)):
        order=["em","online","adam"];start=(i+j)%3
        for method in order[start:]+order[:start]:
            t=time.perf_counter()
            subprocess.run([sys.executable,str(root/"transfer.py"),data,method,str(seed),str(root/"transfer_runs"/corpus)],env=env,check=True)
            rows.append(dict(corpus=corpus,seed=seed,method=method,cold_s=time.perf_counter()-t,cpu=cpu))
            (root/"transfer_cold.json").write_text(json.dumps(rows,indent=2)+"\n")
