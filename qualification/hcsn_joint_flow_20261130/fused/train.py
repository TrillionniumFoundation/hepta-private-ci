"""Compare full dual-wall native training against two eager PyTorch paths and attention."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch.nn import functional as F

from check import BASE,HERE
from fused import install,load
from net import WallPair
from model import Pair
from fit import embed

ARMS=['checkpoint','eager','native','attention']
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def collect(model,inputs,lo,hi):
    x,y,o=inputs
    result=embed(model,x,y,o,lo,hi)
    return dict(r1=float(result['mean'][0]),r5=float(result['mean'][1]),r10=float(result['mean'][2]))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path)
    ap.add_argument('--steps',type=int,default=64);ap.add_argument('--seeds',type=int,nargs='+',default=[17,41,73])
    args=ap.parse_args();torch.set_num_threads(1)
    if hasattr(os,'sched_setaffinity'):
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    src=args.source
    archive=src/'train_dev.npz';heldfile=src/'external_512.npz'
    assert sha(archive)=='ac9d7ec456849d1820e398a14c1485e9c4b96b26c36a8272d6924b98f6cf7d20'
    assert sha(heldfile)=='f79669ef522ce5e6b3664d41255a3c15adb7cf4eaa6fac27fad44211725bfee0'
    def tensors(path):
        with np.load(path) as f:
            return torch.from_numpy(f['images']),torch.from_numpy(f['captions'].astype(np.int64)),f['owners']
    train=tensors(archive);held=tensors(heldfile)
    pool=[np.flatnonzero(train[2]==i) for i in range(2048)]
    quotes=json.loads((BASE/'quotes.json').read_text())
    begin=time.perf_counter();load();compile_s=time.perf_counter()-begin
    doc=dict(seeds=args.seeds,steps=args.steps,compile_s=compile_s,input_sha={f.name:sha(f) for f in [archive,heldfile]},
             torch=str(torch.__version__),results=[],differences={})
    for si,seed in enumerate(args.seeds):
        rng=np.random.default_rng(seed); schedule=[]
        for _ in range(args.steps):
            ids=rng.choice(2048,32,replace=False)
            chosen=np.array([rng.choice(pool[i]) for i in ids])
            schedule.append((ids,chosen))
        last={}
        for name in ARMS[si%4:]+ARMS[:si%4]:
            start=time.perf_counter();torch.manual_seed(seed)
            if name=='attention':
                model=Pair('transformer',2048,quotes)
            else:
                model=WallPair('full',2048,quotes)
                if name=='native':
                    model=install(model)
                elif name=='eager':
                    for tower in [model.img,model.txt]:
                        tower.first.recompute=tower.second.recompute=False
            optimizer=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.001)
            creation=time.perf_counter()-start
            times=[];cpu=[];curve=[];losses=[];gnorm={}
            def score(step):
                at=time.perf_counter()
                v=collect(model,train,2048,2304)
                curve.append(dict(step=step,duration=time.perf_counter()-at,active=sum(times),dev=v))
            score(0)
            for step,(ids,chosen) in enumerate(schedule,1):
                start=time.perf_counter();pc=time.process_time();model.train()
                v=model.img(train[0][ids]);text=model.txt(train[1][chosen])
                scores=v@text.T/.10
                labels=torch.arange(len(ids));loss=(F.cross_entropy(scores,labels)+F.cross_entropy(scores.T,labels))/2
                optimizer.zero_grad();loss.backward()
                gradient=torch.nn.utils.clip_grad_norm_(model.parameters(),float('inf'),error_if_nonfinite=True)
                optimizer.step()
                cpu.append(time.process_time()-pc);times.append(time.perf_counter()-start)
                if step in (1,args.steps):
                    gnorm[str(step)]=float(gradient)
                losses.append(float(loss.detach()))
                if step%16==0 or step==args.steps:score(step)
            at=time.perf_counter();test=collect(model,held,0,512);test_time=time.perf_counter()-at
            if name!='attention':
                last[name]={k:p.detach().numpy().copy() for k,p in model.named_parameters()}
            row=dict(name=name,seed=seed,creation=creation,params=sum(p.numel() for p in model.parameters()),
                     step_wall_s=times,step_cpu_s=cpu,loss=losses,curve=curve,test=test,test_s=test_time,grad_norm=gnorm)
            doc['results'].append(row)
            print(name,seed,'seconds',round(sum(times),3),'R@5',round(test['r5'],5),flush=True)
            (HERE/'progress.tmp').write_text(json.dumps(doc))
        for other in ['checkpoint','native']:
            delta=np.concatenate([(last[other][k]-v).ravel() for k,v in last['eager'].items()])
            orig=np.concatenate([v.ravel() for v in last['eager'].values()])
            doc['differences'][f'{seed}/{other}-eager']=dict(max_abs=float(abs(delta).max()),
                    relative_l2=float(np.linalg.norm(delta)/np.linalg.norm(orig)))
    (HERE/'training.json').write_text(json.dumps(doc,indent=2)+'\n')
    (HERE/'progress.tmp').unlink(missing_ok=True)
if __name__=='__main__':
    main()
