"""Each arm runs in a fresh, awaited OS process with measured startup and exit."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time

def main():
    here=Path(__file__).resolve().parent
    # Pass common --stage/--train/--test/--out values along unchanged.
    flags=sys.argv[1:];out=Path(flags[flags.index('--out')+1]);out.mkdir(exist_ok=True,parents=True)
    clocks=[]
    for i,seed in enumerate((41,83,127)):
        for arm in (('banded','cache') if i%2==0 else ('cache','banded')):
            t=time.perf_counter()
            subprocess.run([sys.executable,str(here/'train.py'),*flags,'--seed',str(seed),'--arm',arm],check=True)
            clocks.append(dict(seed=seed,arm=arm,process_seconds=time.perf_counter()-t))
            (out/'clocks.json').write_text(json.dumps(clocks,indent=2)+'\n')
    for seed in (41,83,127):
        subprocess.run([sys.executable,str(here/'train.py'),*flags,'--seed',str(seed),'--arm','compare'],check=True)
if __name__=='__main__':main()
