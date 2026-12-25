"""Fit grouped exact utility and likelihood models using the training file alone."""
import argparse
import json
import math
import os
from pathlib import Path
import time
import zlib

import numpy as np
import torch
from forecast import Forecaster
from policy_gradient import get,seal
from soft_control import (plan,STOP,TERMINAL,BELONG,KEYS,legal,buy,child)
from window_control import require,BITS

X=((np.arange(256)[:,None]>>np.arange(8))&1)
SEEDS=7001,7002,7003
KINDS='plain','phase'
ARMS='start','likelihood','utility'
CONTROL=Path(__file__).with_name('semantic-inputs.json')


def panel(path,split):
    g=json.loads(CONTROL.read_bytes())['groups'][split]
    require(seal(path)==g['sha'] and path.stat().st_size==g['bytes'],"split")
    counts=np.frombuffer(zlib.decompress(path.read_bytes()),dtype='<i4').reshape(g['people'],256,16,16)
    n=counts.sum((1,2,3))
    require(int(n.sum())==g['samples'] and np.all(n>0) and counts.min()>=0,"mass")
    return int(n.sum()),counts.astype(np.float64)/n[:,None,None,None]


def integrate(planned,events):
    # Empirical mass is not normalized at any observation history. Zero cells remain legal.
    answer,policy,_=planned
    stop=((BELONG@events@TERMINAL)*answer).sum(-1)*STOP
    cost={}
    for h,(m,s) in reversed(list(enumerate(KEYS))):
        if m.bit_count()==2:
            cost[h]=stop[:,h]
            continue
        fees=[stop[:,h]]
        for j in legal(m)[1:]:
            a,b=child(m,s,j,0),child(m,s,j,1)
            fees.append(buy(m,j)*(cost[a]+cost[b]))
        cost[h]=(policy[h]*torch.stack(fees,-1)).sum(-1)
    return math.exp(32/256)*cost[0]


def scores(z,events):
    lp=z.double().log_softmax(-1).reshape(-1,16,16)
    nll=-(events*lp).sum()
    ce=-integrate(plan(lp.exp()),events).sum().log()
    return ce,nll


def coordinates(mu,sd):
    return ((torch.tensor(X,dtype=torch.double)-mu)/sd).clamp(-5,5).float()


def train(net,x,events,mode):
    count=48 if mode=='start' else 12
    opt=torch.optim.Adam(net.parameters(),lr=.009 if mode=='start' else .002,foreach=False)
    trace=[]
    for k in range(count):
        opt.zero_grad(set_to_none=True)
        z=net(x)
        if mode=='start' and k not in (0,count-1):
            ce=None
            nll=-(z.double().log_softmax(-1)*events.flatten(1)).sum()
        else:
            ce,nll=scores(z,events)
        if mode=='start':
            loss=nll+.02*net.cross.square().sum()+.01*net.fields.weight.square().sum()
        elif mode=='likelihood':
            loss=nll
        elif mode=='utility':
            loss=.01*nll-ce
        else:
            raise ValueError(mode)
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            net.u1.clamp_(-1,1)
            net.b0.clamp_(-4,4)
            net.b1.clamp_(-4,4)
        if k in (0,count-1):
            trace.append([ce.item(),nll.item(),norm.item()])
    return trace


def fit(source,out,record):
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(mode=0o700)
    start=time.perf_counter()
    n,t=panel(source,'train')
    events=torch.tensor(t.mean(0))
    w=events.sum((1,2))
    x=torch.tensor(X,dtype=torch.double)
    mu=w@x
    sd=(w@(x-mu).square()).sqrt().clamp_min(.0001)
    x=coordinates(mu,sd)
    table={}
    for s in SEEDS:
        for kind in KINDS:
            torch.manual_seed(s)
            key=f'{kind}_{s}'
            table[key]={}
            for mode in ARMS:
                if mode=='start':
                    net=Forecaster(kind)
                else:
                    net,mean,scale=get(out/(key+'_start.pt'),kind)
                    require(torch.equal(mean,mu) and torch.equal(scale,sd),"transform")
                trace=train(net,x,events,mode)
                path=out/(key+'_'+mode+'.pt')
                with path.open('xb') as f:
                    torch.save((net.state_dict(),mu,sd),f)
                again,_,_=get(path,kind)
                with torch.no_grad():
                    z=again(x)
                    require(torch.equal(net(x),z),"reload")
                    a,b=scores(z,events)
                table[key][mode]=dict(trace=trace,sha256=seal(path),soft=a.item(),nll=b.item())
            for mode in ARMS[1:]:
                require(table[key][mode]['trace'][0][:2]==[table[key]['start'][k]
                        for k in ('soft','nll')],"pair")
            print(key,round(time.perf_counter()-start,3),flush=True)
    report=dict(training_n=n,participants=len(t),results=table,device='cpu',
                steps=6*(48+12+12),elapsed=time.perf_counter()-start)
    with record.open('x') as f:
        print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False),file=f)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('source','out','record'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    fit(a.source,a.out,a.record)
