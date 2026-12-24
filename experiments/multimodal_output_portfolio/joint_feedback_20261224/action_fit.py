"""Train a conditionally allocated portfolio of candidates on intact EPIC actions."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoConfig

from action_metrics import Panel,expert,controls,require
from action_read import ACTION_SET,SHORT_SET,digest
from tail_cache import configure,read
from retrieval import Suffix,Allocation,group,seal,value

ARMS=('plain','phase','plain_update','phase_update')


def prefix(path):
    initial=json.loads((path/'private.json').read_bytes())['initial']
    read(path/'initial.pt',initial)
    return torch.load(path/'initial.pt',weights_only=True,map_location='cpu')


def inputs(path,events,train,short=False):
    require(digest(events)==(SHORT_SET if short else ACTION_SET),"selection")
    items=json.loads(events.read_bytes())
    sealed=json.loads((path/'identity.json').read_bytes())
    data=[]
    owners=[]
    texts=[]
    for i in range(8,16) if train else range(8):
        info=sealed[str(i)]
        require(json.loads((path/f'{i:02d}.json').read_bytes())==info,"identity")
        for j,r in enumerate(items[i]):
            owners.append(i)
            texts.append(r['text'])
            for k in range(4):
                f=path/f'{i:02d}_{j:02d}_{k}.pt'
                require(digest(f)==info['activations'][4*j+k],"activation")
                data.append(torch.load(f,weights_only=True,map_location='cpu'))
    panel=Panel(owners,texts,6300 if train else 6712)
    if short:
        require(panel.n==(6 if train else 12) and len(set(owners))==(2 if train else 6),'short')
    else:
        require(panel.n==(37 if train else 36) and panel.counts[0]==(32 if train else 31),"counts")
    ref=torch.stack([row[-1] for row in data]).reshape(panel.n,4,768)
    # Identical text must map to identical original keys.
    unique=panel.lookup[0,panel.targets[:,0]]
    require(torch.equal(ref[unique,0],ref[:,0]),"duplicate key")
    return data,panel,ref


def bundle(pan,ref,mean):
    y=torch.tensor(pan.lookup)
    key=F.normalize(torch.stack([ref[j,i]-mean[i] for i,j in enumerate(y)]),dim=-1)
    ids=torch.tensor(pan.targets)
    valid=torch.tensor(pan.valid)
    mass=torch.tensor(pan.w,dtype=torch.double)
    return key,ids,valid,mass


def predict(net,q,mean,item):
    key,_,valid,_=item
    p,u=net(q,mean,key)
    p=p*valid
    return p/p.sum(-1,keepdim=True),u


def objectives(p,item):
    _,truth,_,mass=item
    t=value(p,truth)
    require(bool((t>0).all() and (t<=1+1e-12).all()),'probability')
    loss=(1+math.expm1(-1/8)*t).prod(-1)+(math.exp(-1)-math.exp(-.5))*t.prod(-1)
    ce=-(mass@loss).log()
    nll=-(mass@t.log().mean(-1))
    return ce,nll


def fit(kind,criterion,cfg,initial,inputs,mean,out,steps=20):
    torch.manual_seed(9371)
    data,pan,ref=inputs
    item=bundle(pan,ref,mean)
    update=kind.endswith('_update')
    suffix=Suffix(cfg,initial).requires_grad_(update)
    actor=Allocation(kind.split('_')[0])
    frozen,origin=seal(suffix),seal(actor)
    updates=[dict(params=actor.parameters(),lr=.015)]
    if update:
        updates.append(dict(params=suffix.parameters(),lr=.00005))
    opt=torch.optim.Adam(updates,foreach=False)
    grads={}
    logs=[]
    started=time.perf_counter()
    for i in range(steps):
        opt.zero_grad(set_to_none=True)
        q=group(suffix,data,block=True) if update else ref
        p,_=predict(actor,q,mean,item)
        ce,nll=objectives(p,item)
        loss=-ce if criterion=='utility' else nll
        loss.backward()
        if i in (0,steps-1):
            logs.append([ce.item(),nll.item()])
        for tag,net in [('encoder',suffix),('actor',actor)]:
            for name,param in net.named_parameters():
                k=tag+'.'+name
                if not param.requires_grad:
                    require(param.grad is None,'freeze')
                    continue
                g=param.grad
                require(g is not None and torch.isfinite(g).all(),'gradient')
                grads[k]=max(grads.get(k,0),g.double().norm().item())
        opt.step()
        with torch.no_grad():
            actor.logscale.clamp_(math.log(.5),math.log(80.))
            actor.u1.clamp_(-1,1)
            actor.b0.clamp_(-4,4)
            actor.b1.clamp_(-4,4)
    delta={k:int((p!=initial[k]).sum().item()) for k,p in suffix.named_parameters()}
    require(all((n>0)==update for n in delta.values()),'encoder changes')
    require(seal(actor)!=origin,'no update')
    with out.open('xb') as f:
        torch.save((actor.state_dict(),suffix.state_dict()),f)
    return dict(steps=steps,logs=logs,seconds=time.perf_counter()-started,delta=delta,gradients=grads,
          initial_actor=origin,initial_suffix=frozen,suffix=seal(suffix),actor=seal(actor),file=digest(out))


def checkpoint(path,kind,cfg,info):
    require(digest(path)==info['file'],"weight binding")
    a,b=torch.load(path,weights_only=True,map_location='cpu')
    net=Allocation(kind.split('_')[0])
    net.load_state_dict(a,strict=True)
    tail=Suffix(cfg,b)
    require(seal(net)==info['actor'] and seal(tail)==info['suffix'],"state identity")
    return net,tail


@torch.no_grad()
def score(cfg,initial,xs,train,mean,settings,fit,out):
    data,pan,ref=xs
    raw=ref.double().numpy()
    baselines=controls(raw,train.double().numpy().mean(0),pan,settings)
    record={k:pan.evaluate(p) for k,p in baselines.items()}
    item=bundle(pan,ref,mean)
    keys=Suffix(cfg,initial)
    require(torch.equal(group(keys,data),ref),'full model agreement')
    err=0.
    mask_err=0.
    for name,r in fit.items():
        kind=name.split('-',1)[0]
        net,tail=checkpoint(out/(name+'.pt'),kind,cfg,r)
        q=group(tail,data) if kind.endswith('_update') else ref
        p,u=predict(net,q,mean,item)
        require(bool((u.diagonal(dim1=1,dim2=2)==0).all()),"mask")
        for j in range(4):
            alt=q.clone()
            alt[:,j]=alt[:,j].roll(1,0)
            z,_=predict(net,alt,mean,item)
            mask_err=max(mask_err,(p[:,j]-z[:,j]).abs().max().item())
        vals=pan.evaluate(p.numpy())
        ce,nll=objectives(p,item)
        err=max(err,abs(ce.item()-vals['all']['ce']),
                  abs(nll.item()-np.mean(vals['all']['nll'])))
        record[name]=vals
    require(err<2e-12 and mask_err==0,'reporting checks')
    return dict(exact_error=err,masked_difference=mask_err,records=pan.n,keys=pan.counts.tolist(),
           people=len(set(pan.group)),results=record)


def write(path,obj):
    with path.open('x') as f:
        print(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False,default=lambda x:x.tolist()),file=f)


def train_models(cfg,initial,xs,out,record,steps=20):
    t=time.perf_counter()
    out.mkdir(mode=0o700)
    data,pan,ref=xs
    mean=ref.mean(0)
    net=Suffix(cfg,initial)
    with torch.no_grad():
        require(torch.equal(group(net,data),ref),"base")
        gap=(group(net,data,block=True)-ref).abs().max().item()
        require(gap<1e-5,"batched")
    settings=expert(ref.double().numpy(),pan)
    results={}
    for kind in ARMS:
        for mode in ('utility','likelihood'):
            tag=kind+'-'+mode
            result=fit(kind,mode,cfg,initial,xs,mean,out/(tag+'.pt'),steps)
            results[tag]=result
            print(tag,round(result['seconds'],2),flush=True)
    require(len({r['initial_actor'] for r in results.values()})==1,'same control')
    require(len({r['initial_suffix'] for r in results.values()})==1,'same encoder')
    write(record,dict(settings=settings,fit=results,batch_gap=gap,seconds=time.perf_counter()-t))


def run(model,original,path,events,out,frozen,report):
    configure()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    state=prefix(original)
    x=inputs(path,events,True)
    train_models(cfg,state,x,out,frozen)
    t=time.perf_counter()
    sealed=json.loads(frozen.read_bytes())
    result={}
    for name,items in [('train',x),('evaluation',inputs(path,events,False))]:
        result[name]=score(cfg,state,items,x[2],x[2].mean(0),sealed['settings'],sealed['fit'],out)
    result.update(frozen=digest(frozen),seconds=time.perf_counter()-t)
    write(report,result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('model','original','path','events','out','frozen','report'):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    run(args.model,args.original,args.path,args.events,args.out,args.frozen,args.report)
