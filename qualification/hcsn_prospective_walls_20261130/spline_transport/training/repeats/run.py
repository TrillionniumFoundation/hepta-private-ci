"""Repeat the pre-fixed cold training clocks, checking full outputs and weight tensors."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import torch

def main():
    here=Path(__file__).resolve().parents[1]
    flags=sys.argv[1:];idx=flags.index('--out')+1;parent=Path(flags[idx])
    records=[]
    for rep,seeds in enumerate(((83,127,41),(127,41,83),(41,83,127)),1):
        dest=parent/f'repeat{rep}';dest.mkdir(exist_ok=True)
        child_flags=flags.copy();child_flags[idx]=str(dest)
        for j,seed in enumerate(seeds):
            for arm in (('cache','banded') if (j+rep)%2 else ('banded','cache')):
                key=f'{seed}-{arm}'
                start=time.perf_counter()
                subprocess.run([sys.executable,str(here/'train.py'),*child_flags,'--seed',str(seed),'--arm',arm],check=True)
                elapsed=time.perf_counter()-start
                new=json.loads((dest/f'{key}.json').read_text());old=json.loads((parent/f'{key}.json').read_text())
                if new['sets']!=old['sets'] or new['history']!=old['history']:
                    raise ValueError('model scores or trajectory changed')
                x=torch.load(dest/f'{key}.pt',weights_only=True);y=torch.load(parent/f'{key}.pt',weights_only=True)
                if set(x)!=set(y) or not all(torch.equal(x[k],y[k]) for k in x):raise ValueError('weights differ')
                records.append(dict(repetition=rep,seed=seed,arm=arm,process_seconds=elapsed,fit_seconds=new['fit_seconds'],
                                    compiler_seconds=new['compiler_seconds'],table_seconds=new['table_seconds'],
                                    identical_weights=True,identical_scores_and_losses=True))
                (parent/'repeat-clocks.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
