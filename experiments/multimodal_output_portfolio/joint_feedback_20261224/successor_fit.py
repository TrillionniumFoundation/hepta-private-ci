"""Train and freeze all arms before opening successor evaluation activations."""
import argparse
import json
import math
from pathlib import Path
import time
import torch
import torch.nn.functional as F
from transformers import AutoConfig
import numpy as np
from action_fit import ARMS,configure,prefix,inputs,bundle,write,digest
from action_metrics import require
from retrieval import Suffix,group,seal
from successor import Portfolio,value,separate,targets
from successor_metrics import ordering,schedule,plan,score,quality


class Batch:
    def __init__(self,xs,indices,mean):
        rows,panel,ref=xs
        src,dest=indices
        self.k=bundle(panel,ref,mean)[0]
        self.rows=[rows[4*i+j] for i in src for j in range(4)]
        self.x=ref[src]
        self.mean=mean
        self.m,self.y,self.w=map(torch.tensor,schedule(panel,src,dest))
        self.people=len(set(panel.group[src]))
        self.n=len(src)
        self.counts=self.m[0].sum(-1).tolist()

    def feed(self,tail,update,training):
        q=group(tail,self.rows,block=training) if update else self.x
        return q,self.mean,self.k,self.m


def batch(path,events,mean=None):
    train=mean is None
    xs=inputs(path,events,train)
    events=json.loads(events.read_bytes())
    ordered=ordering(events[8:] if train else events[:8])
    b=Batch(xs,ordered,xs[2].mean(0) if train else mean)
    require((b.n,b.people)==((29,7) if train else (28,7)),"sequences")
    return b


@torch.no_grad()
def inspect_model(net,tail,b,update,preset=None):
    args=b.feed(tail,update,False)
    out=net(*args)
    inp=targets(out,b.y)
    values=[value(*inp,b.y,b.w,t) for t in (False,True)]
    facts=plan(*(a.numpy() for a in (*inp,b.y,b.w)),preset=preset)
    e=max(abs(v.item()-facts['scores']['policy'][name])
          for v,name in zip(values,('ce','mean'),strict=True))
    # Permute keys, keeping the same physical observations and translating output slots.
    g=torch.Generator().manual_seed(813)
    kk=b.k.shape[1]
    order=torch.stack([torch.randperm(kk,generator=g) for _ in range(4)])
    head=torch.arange(4)[:,None]
    keys=b.k[head,order]
    perm=b.m[:,head,order]
    got=net(args[0],b.mean,keys,perm)
    back=order.argsort(-1)
    d,u,p,v,s=got
    s=s[:,head,back][...,head,back]
    restored=(d[:,head,back],u,p[:,head,back],v[:,head,back],s)
    gap=max(float((a-b).abs().max()) for a,b in zip(out,restored,strict=True))
    require(gap<1e-5 and e<5e-13,'evaluation consistency')
    facts.update(numeric_error=e,permutation_error=gap)
    return facts


def train(tag,cfg,state,b,path,steps):
    kind,criterion=tag.split('-')
    update=kind.endswith('_update')
    torch.manual_seed(9371)
    tail=Suffix(cfg,state).requires_grad_(update)
    net=Portfolio(kind.split('_')[0])
    start=seal(net)
    original=seal(tail)
    groups=[dict(params=net.parameters(),lr=.015)]
    if update:
        groups.append(dict(params=tail.parameters(),lr=.00005))
    opt=torch.optim.Adam(groups,foreach=False)
    params=[t for g in opt.param_groups for t in g['params']]
    logs=[]
    begin=time.perf_counter()
    for j in range(steps):
        opt.zero_grad(set_to_none=True)
        inp=targets(net(*b.feed(tail,update,True)),b.y)
        values=value(*inp,b.y,b.w,criterion=='mean',check=True)
        obj=values[0]
        if not j:
            split=separate(params,values)
        logs.append(float(obj.detach()))
        (-obj).backward()
        require(all(t.grad is not None and torch.isfinite(t.grad).all() for t in params),'gradient')
        require(all((t.grad is not None)==update for t in tail.parameters()),'frozen gradient')
        opt.step()
        with torch.no_grad():
            net.constrain()
        del inp,obj,values
    diff={k:int((p!=state[k]).sum()) for k,p in tail.named_parameters()}
    require(all((k>0)==update for k in diff.values()) and seal(net)!=start,"update")
    with path.open("xb") as f:
        torch.save((net.state_dict(),tail.state_dict()),f)
    facts=inspect_model(net,tail,b,update)
    return dict(steps=steps,initial=start,encoder=original,model=seal(net),suffix=seal(tail),
        checkpoint=digest(path),update=diff,curve=logs,gradient=split,train=facts,
        seconds=time.perf_counter()-begin)


def reload(tag,cfg,path,info):
    kind=tag.split('-')[0]
    require(digest(path)==info['checkpoint'],'file')
    weights,last=torch.load(path,map_location='cpu',weights_only=True)
    net=Portfolio(kind.split('_')[0])
    net.load_state_dict(weights,strict=True)
    tail=Suffix(cfg,last)
    require(seal(net)==info['model'] and seal(tail)==info['suffix'],'reload')
    return net,tail,kind.endswith('_update')


def basic(b,selected=None):
    x=F.normalize(b.x-b.mean,dim=-1).double()
    lookup=torch.einsum('nmd,tkd->ntmk',x,b.k.double())
    measures=dict(same=lookup.diagonal(dim1=1,dim2=2).transpose(1,2),all=lookup.mean(2))
    def evaluate(logit):
        p=logit.masked_fill(~b.m,-torch.inf).softmax(-1)
        hit=p.gather(-1,b.y[...,None]).squeeze(-1)
        return score(quality(hit.numpy(),33),b.w.numpy())
    stats=dict(uniform=evaluate(torch.zeros_like(measures['same'])))
    scale={}
    for name,l in measures.items():
        s=selected[name] if selected is not None else max((.5,2,5,10,20,40,80),
              key=lambda t:evaluate(t*l)['ce'])
        stats[name]=evaluate(l*s)
        scale[name]=s
    return dict(scores=stats,scale=scale)


def train_all(b,cfg,state,dest,record,steps=12):
    dest.mkdir(mode=0o700)
    with torch.no_grad():
        net=Suffix(cfg,state)
        require(torch.equal(group(net,b.rows),b.x),'suffix identity')
    fit={}
    for arm in ARMS:
        for mode in ('risk','mean'):
            tag=arm+'-'+mode
            info=train(tag,cfg,state,b,dest/(tag+'.pt'),steps)
            fit[tag]=info
            print(tag,round(info['seconds'],3),flush=True)
    require(len({i['initial'] for i in fit.values()})==1 and
            len({i['encoder'] for i in fit.values()})==1,"matched initial states")
    write(record,dict(fit=fit,controls=basic(b),people=b.people,n=b.n,counts=b.counts))


def evaluate(b,cfg,dest,record,report):
    r=json.loads(record.read_bytes())
    t=time.perf_counter()
    stats={}
    for tag,info in r['fit'].items():
        net,tail,update=reload(tag,cfg,dest/(tag+'.pt'),info)
        stats[tag]=inspect_model(net,tail,b,update,info['train']['preset'])
    write(report,dict(frozen=digest(record),results=stats,controls=basic(b,r['controls']['scale']),
          people=b.people,n=b.n,counts=b.counts,seconds=time.perf_counter()-t))


def run(model,original,path,events,out,frozen,report):
    configure()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    b=batch(path,events)
    train_all(b,cfg,prefix(original),out,frozen)
    evaluate(batch(path,events,b.mean),cfg,out,frozen,report)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('model','original','path','events','out','frozen','report'):
        p.add_argument(name,type=Path)
    run(**vars(p.parse_args()))
