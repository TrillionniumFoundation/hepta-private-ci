"""Matched isolated replay of each model at its dev-selected checkpoint only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
import torch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'long'));import curve
sys.path.insert(0,str(HERE.parent/'controls'));import controls
prev=curve.previous
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def one(a):
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    x,y=prev.get_data(a.train,a.test)[2];s=a.seed;n=f'{s}-{a.arm}';ref=None
    for k,v in prev.PINS.items():assert prev.blob((a.stage/k).read_bytes())==v
    sys.path.insert(0,str(a.stage))
    if a.arm in ('banded','cache'):
        p=a.long;h=json.loads((p/(n+'-held.json')).read_text());idx=str(h['selected']);ref=h['checkpoints'][idx]['metrics']
        fit=json.loads((p/(n+'-selection.json')).read_text());w=p/f'{n}-{idx}.pt'
        assert sha(w)==fit['budgets'][idx]['sha256']
        net,*_=curve.init(a);net.load_state_dict(torch.load(w,weights_only=True))
        val=prev.evaluate(net,(x,y))
    elif a.arm in ('random','trained'):
        p=a.direct;w=p/(n+'.pt');fit=json.loads((p/(n+'-fit.json')).read_text());assert sha(w)==fit['weights_sha256']
        ref=json.loads((p/(n+'-held.json')).read_text());net=prev.make_model(s,None);net.load_state_dict(torch.load(w,weights_only=True))
        val=prev.evaluate(net,(x,y))
    elif a.arm in ('lif','small','wide'):
        p=a.controls;ref0=json.loads((p/(n+'-held.json')).read_text());idx=str(ref0['selected']);ref=ref0['outcomes'][idx]
        fit=json.loads((p/(n+'-selection.json')).read_text());w=p/f'{n}-{idx}.pt';assert sha(w)==fit['checks'][idx]['sha256']
        net=controls.model(a.arm,s).eval();net.load_state_dict(torch.load(w,weights_only=True))
        with torch.no_grad():val=controls.stats(net(x),y)
    else:
        p=a.controls;w=p/(a.arm+'.npz');fit=json.loads((p/'0-ridge-selection.json').read_text())
        assert sha(w)==fit['choices'][a.arm]['sha256']
        z=np.load(w);raw=z['scale']*((controls.features(x)-z['mu'])/z['sd']@z['W']+z['intercept'])
        val=controls.stats(raw,y);ref=json.loads((p/'0-ridge-held.json').read_text())[a.arm]
    assert val['labels']==ref['labels'] and val['logits']==ref['logits']
    (a.out/(n+'.json')).write_text(json.dumps({'exact_held_logits':True,'nll':val['nll'],'n':val['n'],'correct':val['correct']})+'\n')

def main():
    p=argparse.ArgumentParser()
    for k in ['stage','train','test','long','controls','direct','out']:p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--mode',default='run');p.add_argument('--seed',type=int,default=0);p.add_argument('--arm',default='ridge')
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    if a.mode=='one':one(a);return
    flags=[]
    for k in ['stage','train','test','long','controls','direct','out']:flags+=['--'+k,str(getattr(a,k))]
    order=[(s,arm) for s in (41,83,127) for arm in ('banded','cache','random','trained','lif','small','wide')]+[(0,'ridge'),(0,'ridge12')]
    order=np.random.default_rng(9283).permutation(len(order)).tolist(),order
    times=[]
    for ix in order[0]:
        s,arm=order[1][ix];t=time.perf_counter()
        subprocess.run([sys.executable,__file__,*flags,'--mode','one','--seed',str(s),'--arm',arm],check=True)
        sec=time.perf_counter()-t;r=json.loads((a.out/f'{s}-{arm}.json').read_text())
        times.append(dict(seed=s,arm=arm,held_replay_process_seconds=sec,**r))
        (a.out/'replay.json').write_text(json.dumps(times,indent=2)+'\n')
if __name__=='__main__':main()
