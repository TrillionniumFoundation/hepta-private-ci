"""Participant-balanced estimates of the joint law of a paid bit and a later target."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import torch
import torch.nn as nn
from switch import phase
from window_control import (BITS, GAIN, FEE, require, marginal, evaluate, schedule, forward, scalar)


def data(folder,train):
    hashes=json.loads((folder/'seal.json').read_bytes())
    require(len(hashes)==16,"input count")
    blocks=[]
    for i in range(8,16) if train else range(8):
        s=(folder/f'clip{i:02d}.json').read_bytes()
        require(hashlib.sha256(s).hexdigest()==hashes[i],"input")
        d=json.loads(s)
        require(d['split']==('train' if train else 'eval'),"partition")
        for r in d['rows']:
            blocks.append((i,r['signals']))
    g=np.array([i for i,_ in blocks])
    require(len(set(g))==8,"subjects")
    a,b,c,d=np.array([s for _,s in blocks]).transpose(1,0,2)
    prior=(a+b)/2
    weight=1/(8*np.bincount(g)[g])
    return dict(x=np.stack((prior,b-a),-1),history=(b>a).astype(int),
                observation=(c>prior).astype(int),target=scalar(d>prior),weight=weight,groups=g)


def empirical(train,inputs):
    guide=train['history']
    v=train['observation']
    y=BITS[train['target']]
    w=train['weight']*len(v)
    pair=2*v+y
    marginal_counts=np.zeros((4,2,4))
    for j in range(4):
        np.add.at(marginal_counts[j],(guide[:,j],pair[:,j]),w)
    prior=np.ones((len(inputs),16,16))
    for j in range(4):
        m=marginal_counts[j,inputs[:,j]]+.5
        m=m/m.sum(-1,keepdims=True)
        prior*=m[:,2*BITS[:,j,None]+BITS[None,:,j]]
    diff=(inputs[:,None]!=guide).sum(-1)
    wt=np.exp(-.75*diff)*w[None]
    hist=np.eye(256)[16*scalar(v)+train['target']]
    raw=(wt@hist).reshape(-1,16,16)
    prob=raw+32*prior
    return prior,prob/prob.sum((1,2),keepdims=True)


def features():
    # Binary log-linear basis. Pair features include every cross-temporal pair.
    levels=np.concatenate([np.repeat(BITS,16,axis=0),np.tile(BITS,(16,1))],axis=-1)*2-1
    pair=np.stack([levels[:,i]*levels[:,j] for i in range(8) for j in range(i)],axis=1)
    return torch.tensor(levels,dtype=torch.float32),torch.tensor(pair,dtype=torch.float32)


class Forecaster(nn.Module):
    def __init__(self,kind):
        super().__init__()
        self.kind=kind
        self.project=nn.Linear(8,16)
        self.fields=nn.Linear(16,8)
        self.cross=nn.Parameter(torch.zeros(28))
        self.b0=nn.Parameter(torch.full((4,),.8675,dtype=torch.float64))
        self.b1=nn.Parameter(torch.full((4,),.8675,dtype=torch.float64))
        self.u1=nn.Parameter(.025*torch.eye(4,dtype=torch.float64))
        self.bits,self.pairs=features()

    def forward(self,x):
        state=self.project(x).tanh()
        if self.kind=='phase':
            state=phase(torch,state,self.b0,self.u1,self.b1,steps=4)
        else:
            u,v=state.double().reshape(-1,2,4,2).unbind(1)
            a=u+(self.b0-.8675)[None,:,None]
            b=v+(self.b1-.8675)[None,:,None]+self.u1@u
            state=torch.stack((a,b),1).reshape(-1,16).float()
        return self.fields(state)@self.bits.T+self.pairs@self.cross


def fit(train,kind,seed):
    torch.manual_seed(seed)
    model=Forecaster(kind)
    init=[v.detach().clone() for v in model.parameters()]
    w=torch.tensor(train['weight'],dtype=torch.float64)
    x=torch.tensor(train["x"],dtype=torch.float64).flatten(1)
    mean=w@x
    sd=(w@(x-mean).square()).sqrt().clamp_min(.0001)
    xx=((x-mean)/sd).clamp(-5,5).float()
    truth=torch.tensor(16*scalar(train['observation'])+train['target'],dtype=torch.long)
    opt=torch.optim.Adam(model.parameters(),lr=.009,foreach=False)
    log=[]
    for i in range(48):
        opt.zero_grad(set_to_none=True)
        nll=nn.functional.cross_entropy(model(xx).double(),truth,reduction='none')@w
        loss=nll+.02*model.cross.square().sum()+.01*model.fields.weight.square().sum()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            model.u1.clamp_(-1,1)
            model.b0.clamp_(-4,4)
            model.b1.clamp_(-4,4)
        if i in (0,47):
            log.append(float(nll.detach()))
    return (model,mean,sd),dict(nll=log,changes=[int((p!=q).sum().item()) for
                                     p,q in zip(model.parameters(),init)])


@torch.no_grad()
def predict(fitted,inputs):
    model,center,scale=fitted
    x=torch.tensor(inputs,dtype=torch.float64).flatten(1)
    xx=((x-center)/scale).clamp(-5,5).float()
    return model(xx).double().softmax(-1).numpy().reshape(-1,16,16)


def decision_table(laws):
    policies={}
    for name,p in laws.items():
        for kind in ('feedback','preset','immediate','neutral','separate'):
            mode='feedback' if kind=='separate' else kind
            policies[name,kind]=schedule(marginal(p) if kind=='separate' else p,mode)
    return policies


def run(folder,out,result):
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(mode=0o700)
    start=time.perf_counter()
    train=data(folder,True)
    models={}
    info={}
    for s in (7001,7002,7003):
        for k in ('plain','phase'):
            name=f'{k}_{s}'
            models[name],info[name]=fit(train,k,s)
            model,center,scale=models[name]
            with (out/(name+'.pt')).open('xb') as f:
                torch.save((model.state_dict(),center,scale),f)
    test=data(folder,False)
    require(not set(train['groups'])&set(test['groups']),"overlap")
    prior,hist=empirical(train,test['history'])
    laws={'factor':prior,'smoothed':hist,**{k:predict(v,test['x']) for k,v in models.items()}}
    for k in ('plain','phase'):
        laws[k]=np.mean([laws[f'{k}_{j}'] for j in (7001,7002,7003)],axis=0)
    strategies=decision_table(laws)
    # Save all response actions, including both possible first events, before execution.
    def sha(values):
        return hashlib.sha256(b''.join(np.asarray(y,dtype='<i8').tobytes() for y in values)).hexdigest()
    bindings={'/'.join(k):sha([d['first'],d['second'],*d['decode'].values()]) for k,d in strategies.items()}
    with (out/'policy.json').open('x') as f:
        print(json.dumps(bindings,sort_keys=True),file=f)
    result_table={}
    for (name,kind),plan in strategies.items():
        val,r=forward(laws[name],plan,test['observation'])
        require(np.all(r<=2),"price")
        result_table[name,kind]=val
    n=len(test['x'])
    helpers={'zero':np.zeros(n,int),'one':np.full(n,15,int),'trend':scalar(test['history'])}
    for name,v in helpers.items():
        result_table['constant',name]=np.column_stack([v,np.full(n,33),np.zeros(n,int)])
    record=dict(train_n=len(train['x']),eval_n=n,fit=info,results={},difference={},nll={})
    for k,q in laws.items():
        p=q[np.arange(n),scalar(test['observation']),test['target']]
        record['nll'][k]=float(-test['weight']@np.log(p))
    participant={}
    for key,val in result_table.items():
        row,subject=evaluate(val,test['target'],test['weight'],test['groups'])
        participant[key]=subject
        record['results'].setdefault(key[0],{})[key[1]]=row
    for name in laws:
        z=participant[name,'feedback']
        a=record['results'][name]
        for kind,record_k in a.items():
            d=z-participant[name,kind]
            record['difference'].setdefault(name,{})[kind]=dict(
                ce=a['feedback']['ce']-record_k['ce'],
                win=int((d>1e-12).sum()),loss=int((d< -1e-12).sum()),
                tie=int((abs(d)<=1e-12).sum()))
    record["seconds"]=time.perf_counter()-start
    with result.open("x") as f:
        print(json.dumps(record,indent=2,sort_keys=True,allow_nan=False),file=f)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('folder','out','result'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    run(a.folder,a.out,a.result)
