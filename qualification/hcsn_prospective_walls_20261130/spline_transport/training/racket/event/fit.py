"""Three matched complete-graph RacketSports fits using the frozen transfer harness."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
import torch
import port
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import transfer
ARMS=('off','independent','a2')

def make(a):
    net,*_=transfer.curve.init(a)
    return net if a.arm=='off' else port.set_kind(net,a.arm)

def main():
    p=argparse.ArgumentParser()
    for k in ('stage','data','out','base'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--mode',choices=('run','fit','score'),default='run')
    p.add_argument('--arm',choices=ARMS);p.add_argument('--seed',type=int)
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    if a.mode=='run':
        flags=sum((['--'+k,str(getattr(a,k))] for k in ('stage','data','out','base')),[])
        order=[(s,arm) for i,s in enumerate(transfer.SEEDS) for arm in np.roll(np.array(ARMS),i)]
        for mode in ('fit','score'):
            records=[]
            for s,arm in order:
                t=time.perf_counter()
                subprocess.run([sys.executable,__file__,*flags,'--mode',mode,'--arm',arm,'--seed',str(s)],check=True)
                sec=time.perf_counter()-t
                r=dict(seed=s,arm=arm,process_seconds=sec)
                if mode=='fit':
                    f=json.loads((a.out/f'{s}-{arm}-fit.json').read_text())
                    r.update(selected=f['selected'],sha256=f['sha256'],batch_digest=f['batch_digest'])
                records.append(r);print(mode,s,arm,round(sec,3),flush=True)
            if mode=='fit':
                assert len(records)==9
                for s in transfer.SEEDS:assert len({r['batch_digest'] for r in records if r['seed']==s})==1
            (a.out/('seal.json' if mode=='fit' else 'score-clocks.json')).write_text(json.dumps(records,indent=2)+'\n')
        return
    for filename,sha in transfer.original.PINS.items():assert transfer.original.blob((a.stage/filename).read_bytes())==sha
    sys.path.insert(0,str(a.stage));torch.set_num_threads(1);torch.set_num_interop_threads(1)
    transfer.make=make;transfer.NEURAL=ARMS;transfer.logits=lambda n,x,arm:n(x)[0].mean(0)
    st=a.out/f'{a.seed}-{a.arm}.pt'
    if a.mode=='fit':
        r=transfer.fit(a,st)
        if a.arm=='off':
            orig=torch.load(a.base/f'{a.seed}-banded.pt',weights_only=True)
            new=torch.load(st,weights_only=True)
            assert all(torch.equal(v,new[k]) for k,v in orig.items())
            r['reproduces_previous_selected_parameters']=True
    else:r=transfer.score(a,st)
    (a.out/f'{a.seed}-{a.arm}-{a.mode}.json').write_text(json.dumps(r,indent=2)+'\n')

if __name__=='__main__':main()
