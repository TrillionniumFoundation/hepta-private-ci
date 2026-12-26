"""Paired frozen initializations, exact policy gradients and hard-policy evaluation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np
import torch
from forecast import data,Forecaster
from window_control import require,forward,schedule,evaluate
from soft_control import objectives


def seal(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def get(path,kind):
    state,mu,sd=torch.load(path,map_location='cpu',weights_only=True)
    m=Forecaster(kind)
    m.load_state_dict(state,strict=True)
    return m,mu,sd


def inputs(t,mu,sd):
    x=torch.tensor(t['x'],dtype=torch.double).flatten(1)
    return (((x-mu)/sd).clamp(-5,5).float(),
         torch.tensor(t['observation']),torch.tensor(t['target']),torch.tensor(t['weight']))


def fit(init,kind,arm,t,dest):
    net,mu,sd=get(init,kind)
    x,*args=inputs(t,mu,sd)
    opt=torch.optim.Adam(net.parameters(),lr=.002,foreach=False)
    logs=[]
    for i in range(12 if arm!='start' else 0):
        opt.zero_grad(set_to_none=True)
        ce,nll=objectives(net(x),*args)
        loss=nll if arm=='likelihood' else .01*nll-ce
        loss.backward()
        z=torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            net.u1.clamp_(-1,1)
            net.b0.clamp_(-4,4)
            net.b1.clamp_(-4,4)
        if i in (0,11):
            logs.append([ce.item(),nll.item(),z.item()])
    with dest.open('xb') as f:
        torch.save((net.state_dict(),mu,sd),f)
    return logs


@torch.no_grad()
def score(path,kind,t):
    net,mu,sd=get(path,kind)
    x,*args=inputs(t,mu,sd)
    z=net(x)
    ce,nll=objectives(z,*args)
    p=z.double().softmax(-1).numpy().reshape(-1,16,16)
    hard=schedule(p)
    val,_=forward(p,hard,t['observation'])
    metrics,people=evaluate(val,t['target'],t['weight'],t['groups'])
    return dict(soft=ce.item(),nll=nll.item(),hard=metrics['ce'],detail=metrics),people


def run(folder,frozen,out,record):
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(2205)
    start=time.perf_counter()
    out.mkdir(mode=0o700)
    train=data(folder,True)
    labels=('start','likelihood','utility')
    names=[(f'{k}_{s}',k) for k in ('plain','phase') for s in (7001,7002,7003)]
    table={}
    for name,k in names:
        init=frozen/(name+'.pt')
        prior=seal(init)
        table[name]={'initial':prior}
        for r in labels:
            path=out/(name+'_'+r+'.pt')
            logs=fit(init,k,r,train,path)
            require(prior==seal(init),"initial changed")
            table[name][r]=dict(checkpoint=seal(path),logs=logs)
        require(table[name]['likelihood']['logs'][0][:2]==table[name]['utility']['logs'][0][:2],"pair")
        print(name,'trained',round(time.perf_counter()-start,3),flush=True)
    with (out/'frozen.json').open('x') as f:
        print(json.dumps(table,sort_keys=True,allow_nan=False),file=f)
    test=data(folder,False)
    require(not set(train['groups'])&set(test['groups']),"overlap")
    for name,k in names:
        group={}
        row=table[name]
        for r in labels:
            path=out/(name+'_'+r+'.pt')
            require(row[r]['checkpoint']==seal(path),"not frozen")
            row[r]['train']=score(path,k,train)[0]
            row[r]['evaluation'],group[r]=score(path,k,test)
        for base in ('start','likelihood'):
            delta=group['utility']-group[base]
            row['vs_'+base]=dict(win=int((delta>1e-12).sum()),loss=int((delta< -1e-12).sum()),
                tie=int((abs(delta)<=1e-12).sum()),**{key:row['utility']['evaluation'][key]-
                row[base]['evaluation'][key] for key in ('hard','soft','nll')})
    means={k:{a:{key:float(np.mean([table[name][a]['evaluation'][key] for name,t in names if k==t]))
                 for key in ('soft','hard','nll')} for a in labels} for k in ('plain','phase')}
    result=dict(beta=24,steps_per_fit=12,fits=12,seeds=[7001,7002,7003],results=table,means=means,
           seconds=time.perf_counter()-start)
    with record.open('x') as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('folder','frozen','out','record'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    run(a.folder,a.frozen,a.out,a.record)
