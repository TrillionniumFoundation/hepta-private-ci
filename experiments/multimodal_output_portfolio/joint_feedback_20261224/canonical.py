"""A precision diagnostic for CPU inference. Explicit binary reduction trees."""
import hashlib
import math
from pathlib import Path

import torch
from prepare import dump,write
from saved import check


def reduce(z):
    while z.size(-1)>1:
        n=z.size(-1)
        if n%2:
            z=torch.cat([z,torch.zeros_like(z[...,:1])],-1)
        z=z[...,::2]+z[...,1::2]
    return z.squeeze(-1)


def linear(w,x,b):
    return (reduce(w.double()*x.double())+b.double()).float()


def nonlinear(x):
    return x.double().tanh().float()


def forward(b,x,mark):
    from carry_torch import carry
    from neural_media_tree import integer_policy
    m,body,proj=b
    w=m.base.weights
    row=linear(w['adapter_w'],x[:,None],w['adapter_b']).flatten()
    hidden=nonlinear(row)
    mark('linear',row)
    mark('adapter',hidden)
    state=carry(m.engine,-.2+.1*hidden.double().reshape(1,2,4,2),torch.zeros(1,1,dtype=torch.double),
                body,steps=4)
    mark('physical',state)
    def compute(h,remaining):
        extra=h.new_tensor([remaining/2,(2-remaining)/2]+[1.]*4)
        a=linear(w['policy_w'],torch.cat([h,extra]),w['policy_b'])
        logits=1.5*nonlinear(a)
        p=logits.double().softmax(0).float()
        counts=integer_policy(p)[0]
        mark('policy',logits)
        mark('counts',torch.tensor(counts))
        return counts
    totals=[0,0,0]
    def heads(h,sign,k):
        delta=h.new_tensor([(2*i-15)/240 for i in range(16)])
        x=h if not sign else nonlinear(h+sign*delta)
        z=linear(w[f'head{k}_w'],x,w[f'head{k}_b'])
        v=z.reshape(64,257) if not k else nonlinear(z)
        mark('head'+str(k),v)
        return v
    def read(f):
        return ((f.reshape(16)+.2)/.1).float()
    h=read(state)
    mark('initial_readout',h)
    z=compute(h,2)
    ordinary=m.begin(x,torch.ones(4),body)
    err=float((m.readout32(ordinary)-h).abs().max())
    totals[0]+=int(z!=integer_policy(m.policy(ordinary))[0])
    for k in range(4):
        v=heads(h,0,k)
        u=m.head(ordinary,k)
        totals[1]+=int((u!=v).sum())
        if k==0:
            totals[2]+=int((u.argmax(-1)!=v.argmax(-1)).sum())
        for s in (-1,1):
            v=heads(h,s,k)
            if k==0:
                levels=v.new_tensor([i/127.5-1 for i in range(256)]+[0.])
                v=reduce(torch.softmax(v.double(),-1)*levels.double()).float()
            means=[]
            for j in range(15):
                t=v[len(v)*j//15:len(v)*(j+1)//15]
                means.append((reduce(t.double())/len(t)).float())
            feedback=torch.stack(means+[h.new_tensor(1.)]).double()
            mark('feedback',feedback)
            features=torch.cat([read64(state),state.new_tensor([int(i==k) for i in range(5)]),
                                feedback,state.new_tensor([0,1,0,1,1,1,1])])
            drive=torch.tanh(reduce(features*proj.weight)+proj.bias).reshape(1,1)
            child=carry(m.engine,state,drive,body,steps=4)
            mark('remaining',child)
            new=read(child)
            mark('child_readout',new)
            compute(new,1)
            for final in range(4):
                for sign in (-1,1):
                    heads(new,sign,final)
    return err,totals


def read64(state):
    return (state.reshape(16)+.2)/.1


@torch.no_grad()
def run(data,fresh,initial,guard,out):
    marks={}
    def mark(k,x):
        d=marks.setdefault(k,hashlib.sha256())
        d.update(x.contiguous().numpy().tobytes())
    err=0.
    counts=[0]*3
    n=0
    for i in range(8,16):
        x=data[i][0]
        mark('input',x)
        a,stats=forward(initial,x,mark)
        n+=1
        counts=[u+v for u,v in zip(counts,stats)]
        err=max(err,a)
    guard()
    write(out,dump(dict(rows=n,trees=n,heads=76*n,readouts=9*n,torch=str(torch.__version__),
          marks={k:v.hexdigest() for k,v in marks.items()},max_initial_error=err,
          root_count_changes=counts[0],root_output_changes=counts[1],text_flips=counts[2])))
