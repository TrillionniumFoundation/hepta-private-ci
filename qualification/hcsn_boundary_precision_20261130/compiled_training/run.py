"""Cyclic sequential cold process runs, all arms and seeds."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

p=argparse.ArgumentParser()
p.add_argument("--data",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
p.add_argument("--python",default=sys.executable)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
arms=["physical","compiled","additive","attention"]
clocks=[]
for order,seed in enumerate((193,397,811)):
    for kind in arms[order:]+arms[:order]:
        start=time.perf_counter()
        subprocess.run([a.python,str(Path(__file__).with_name("train.py")),"--data",str(a.data),
            "--seed",str(seed),"--kind",kind,"--out",str(a.out)],check=True,
            env={**os.environ,"HCSN_PROCESS_START":str(start)})
        clocks.append(dict(seed=seed,kind=kind,external_wall_s=time.perf_counter()-start))
        (a.out/"processes.json").write_text(json.dumps(clocks,indent=1)+"\n")
