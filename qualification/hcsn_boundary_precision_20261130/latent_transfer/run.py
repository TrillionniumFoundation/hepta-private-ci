"""Cold processes pinned to one available CPU, rotated within each seed."""
import argparse
import json
import os
from pathlib import Path
import sys
import subprocess
import time

p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
p.add_argument("--python",default=sys.executable);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
arms=["direct","supervised_online","random_online","supervised_adam","random_adam","hard","wb","attention"]
clocks=[]
for i,seed in enumerate((17,41,73)):
    j=2*i
    for arm in arms[j:]+arms[:j]:
        t=time.perf_counter()
        subprocess.run([a.python,str(Path(__file__).with_name("study.py")),"--data",str(a.data),
            "--seed",str(seed),"--arm",arm,"--out",str(a.out)],check=True,
            env={**os.environ,"HEPTA_CHILD_START":str(t)})
        clocks.append(dict(seed=seed,arm=arm,cold_s=time.perf_counter()-t,cpu=cpu))
        (a.out/"processes.json").write_text(json.dumps(clocks,indent=1)+"\n")
