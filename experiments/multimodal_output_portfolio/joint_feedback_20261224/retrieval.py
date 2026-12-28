"""End-to-end gradients for the terminal PLE and projection, with frozen gallery keys."""
import argparse
from collections import defaultdict
import copy
import hashlib
from itertools import product
import json
import math
import os
from pathlib import Path
import time

import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoConfig
from transformers.models.embedding_gemma2.modeling_embedding_gemma2 import (
    EmbeddingGemma2TextPLEBlock, EmbeddingGemma2RMSNorm)

from switch import phase
from tail_cache import Tail, read, pool, configure, require, output


class Suffix(Tail):
    """Build just the admitted last submodules for an isolated differentiation run."""
    def __init__(self,config,weights):
        nn.Module.__init__(self)
        self.ple=EmbeddingGemma2TextPLEBlock(config)
        self.register_buffer('scale',torch.ones_like(weights['scale']))
        self.norm=EmbeddingGemma2RMSNorm(config.hidden_size,eps=config.rms_norm_eps)
        self.project=nn.Linear(config.hidden_size,config.embedding_dim,bias=False)
        self.load_state_dict(weights,strict=True)
        self.eval()


def group(model,data,block=False):
    if block:
        # Same elementwise suffix and projections, with frozen-prefix tokens concatenated.
        lengths=[q[0].shape[1] for q in data]
        h,l=(torch.cat([row[k] for row in data],1) for k in (0,1))
        tokens=model(h,l).split(lengths,dim=1)
        z=[pool(t,v[2]) for t,v in zip(tokens,data,strict=True)]
    else:
        z=[pool(model(h,l),mask) for h,l,mask,_ in data]
    return torch.cat(z,0).reshape(-1,4,768)


def gallery(ref,mean,seed):
    g=torch.Generator().manual_seed(seed)
    idx=torch.stack([torch.randperm(8,generator=g) for i in range(4)])
    keys=torch.stack([ref[j,i] for i,j in enumerate(idx)])
    return F.normalize(keys-mean[:,None],dim=-1),idx.argsort(1).T.contiguous()


class Allocation(nn.Module):
    def __init__(self,kind):
        super().__init__()
        self.kind=kind
        self.logits=nn.Parameter(torch.zeros(4,4))
        self.logscale=nn.Parameter(torch.full((4,),math.log(10.)))
        if kind in ('phase','plain'):
            self.stem=nn.Linear(4*768,16,bias=False)
            self.identity=nn.Parameter(.01*torch.randn(4,16))
            self.b0=nn.Parameter(torch.full((4,),.8675,dtype=torch.float64))
            self.b1=nn.Parameter(torch.full((4,),.8675,dtype=torch.float64))
            self.u1=nn.Parameter(.025*torch.eye(4,dtype=torch.float64))
            self.policy=nn.Linear(16,4,bias=False)
        self.register_buffer('missing',torch.eye(4,dtype=torch.bool))

    def forward(self,q,mean,keys):
        # Query n,t contains no input from query slot t. Candidate keys are a separate argument.
        obs=F.normalize(q-mean,dim=-1)
        cond=obs[:,None]*~self.missing[:,:,None]
        logits=self.logits.expand(q.size(0),4,4)
        if self.kind in ('phase','plain'):
            h=(self.stem(cond.flatten(2))+self.identity).tanh()
            if self.kind=='phase':
                h=phase(torch,h,self.b0,self.u1,self.b1,steps=4)
            else:
                x,y=h.double().reshape(-1,2,4,2).unbind(1)
                h=torch.stack((x+(self.b0-.8675)[None,:,None],
                      y+(self.b1-.8675)[None,:,None]+self.u1@x),1).reshape(h.shape).float()
            logits=logits+self.policy(h)
        weight=logits.masked_fill(self.missing,-torch.inf).softmax(-1)
        joint=(weight[:,:,:,None]*cond).sum(2)
        score=torch.einsum("ntd,tkd->ntk",joint,keys)*self.logscale.exp()[None,:,None]
        return score.double().softmax(-1),weight


def exact(p):
    part=(1+math.expm1(-1/8)*p).prod(1)
    all_four=p.prod(1)
    return -(part+(math.exp(-1)-math.exp(-.5))*all_four).mean().log()


def brute(p):
    v=[]
    for r in product((0,1),repeat=4):
        prob=torch.where(torch.tensor(r,dtype=torch.bool),p,1-p).prod(1)
        v.append(math.exp(-sum(r)/8-min(r)/2)*prob)
    return -torch.stack(v).sum(0).mean().log()


def gradients():
    p=torch.rand((8,4),dtype=torch.float64,requires_grad=True)
    err=exact(p)-brute(p)
    g,=torch.autograd.grad(err,p)
    return max(abs(err.item()),g.abs().max().item())


def value(pred,truth):
    return pred.gather(2,truth[:,:,None]).squeeze(-1)


def metrics(pred,w,truth):
    p=value(pred,truth)
    good=pred.argmax(-1)==truth
    err=float(abs(exact(p)-brute(p)))
    require(err<1e-13,"closed form")
    require(torch.isfinite(pred).all() and torch.all(w.diagonal(dim1=1,dim2=2)==0),"simplex")
    return dict(ce=exact(p).item(),correct_mass=p.mean(0).tolist(),mean_mass=p.mean().item(),
          top1=good.sum(0).tolist(),hits=int(good.sum()),all_four=int(good.all(1).sum()),
          deterministic_ce=exact(good.double()).item(),allocation=w.double().mean(0).tolist())


def seal(m):
    dig=hashlib.sha256()
    for k,v in sorted(m.state_dict().items()):
        dig.update((k+'\0').encode())
        dig.update(v.detach().contiguous().numpy().tobytes())
    return dig.hexdigest()


def fit(kind,unfreeze,config,initial,train,tx,ty,mean,steps=20):
    torch.manual_seed(9371)
    block=Suffix(config,initial).requires_grad_(unfreeze)
    actor=Allocation(kind)
    start=time.perf_counter()
    a0=seal(actor)
    b0=seal(block)
    mat,labels=ty
    optimizer=torch.optim.Adam([dict(params=actor.parameters(),lr=.015)] +
                  ([dict(params=block.parameters(),lr=.00005)] if unfreeze else []),
                  betas=(.9,.999),eps=1e-8,foreach=False)
    grad=defaultdict(float)
    history=[]
    gap=0.
    for step in range(steps):
        optimizer.zero_grad(set_to_none=True)
        x=group(block,train,block=True) if unfreeze else tx
        pred,w=actor(x,mean,mat)
        p=value(pred,labels)
        obj=exact(p)
        if step in (0,steps-1):
            history.append(float(obj.detach()))
        if unfreeze and not step:
            v=brute(p)
            gs=torch.autograd.grad(v-obj,tuple(block.parameters()),retain_graph=True)
            gap=max(t.abs().max().item() for t in gs)
            require(gap<1e-8,"portfolio derivative")
        (-obj).backward()
        for n,t in block.named_parameters():
            if unfreeze:
                require(t.grad is not None and bool(torch.isfinite(t.grad).all()),"suffix gradient")
                grad[n]=max(grad[n],float(t.grad.double().norm()))
            else:
                require(t.grad is None,"frozen")
        for t in actor.parameters():
            require(t.grad is not None and bool(torch.isfinite(t.grad).all()),"control gradient")
        optimizer.step()
        with torch.no_grad():
            actor.logscale.clamp_(math.log(.5),math.log(80.))
            if kind!='fixed':
                actor.u1.clamp_(-1,1)
                actor.b0.clamp_(-4,4)
                actor.b1.clamp_(-4,4)
    delta={n:int((t!=initial[n]).sum()) for n,t in block.named_parameters()}
    require(all((d>0)==unfreeze for d in delta.values()),"updated layers")
    return actor,block,dict(seconds=time.perf_counter()-start,parameters=sum(
             t.numel() for t in actor.parameters()),steps=steps,history=history,
             suffix_gradients=dict(grad),suffix_delta=delta,gradient_parity=gap,
             control_initial=a0,control_updated=seal(actor),encoder_initial=b0,encoder_updated=seal(block))


def read_data(cache):
    m=json.loads((cache/'private.json').read_bytes())
    def get(path,key):
        read(path,key)
        return torch.load(path,weights_only=True,map_location="cpu")
    w=get(cache/'initial.pt',m['initial'])
    data=[get(cache/f'activation_{i//4:02d}_{i%4}.pt',d) for i,d in enumerate(m['records'])]
    require(len(data)==64,"incomplete")
    ref=torch.stack([r[-1] for r in data]).reshape(16,4,768)
    return w,data,ref


def run(model,cache,out,report,steps=20):
    configure()
    out.mkdir(mode=0o700)
    started=time.perf_counter()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    initial,data,ref=read_data(cache)
    suffix=Suffix(cfg,initial)
    with torch.no_grad():
        baseline=group(suffix,data)
        require(torch.equal(baseline,ref),"complete model and isolated suffix")
        block_gap=(group(suffix,data[32:],True)-ref[8:]).abs().max().item()
        require(block_gap<1e-5,"batching")
    x=ref[8:]
    mean=x.mean(0)
    tg=gallery(x,mean,6300)
    record=dict(grad_error=gradients(),batch_gap=block_gap,fit={},train={},evaluation={},
              query_mask_max=0.,model_dims={k:p.numel() for k,p in suffix.named_parameters()})
    require(record['grad_error']<1e-13,"derivative")
    frozen={}
    for name,kind,unfreeze in [('fixed','fixed',False),('plain','plain',False),('phase','phase',False),
                              ('plain_update','plain',True),('phase_update','phase',True)]:
        actor,net,rec=fit(kind,unfreeze,cfg,initial,data[32:],x,tg,mean,steps)
        record['fit'][name]=rec
        dest=out/(name+'.pt')
        with dest.open('xb') as f:
            torch.save((actor.state_dict(),net.state_dict()),f)
        a,b=torch.load(dest,weights_only=True,map_location='cpu')
        act=Allocation(kind)
        act.load_state_dict(a)
        back=Suffix(cfg,b)
        require(seal(act)==rec['control_updated'] and seal(back)==rec['encoder_updated'],"checkpoint")
        frozen[name]=(act,back)
        print(name,rec['history'],round(rec['seconds'],3),flush=True)
    for k in ('plain','phase'):
        require(record['fit'][k]['control_initial']==record['fit'][k+'_update']['control_initial'],"pair")
    output(out/'frozen.json',record['fit'])
    record['seconds_to_seal']=time.perf_counter()-started
    with torch.no_grad():
        for label,s,seed in [('train',slice(8,16),6300),('evaluation',slice(0,8),6712)]:
            r=ref[s]
            keys,truth=gallery(r,mean,seed)
            for name,(control,net) in frozen.items():
                q=group(net,data[32:] if label=='train' else data[:32])
                prob,weights=control(q,mean,keys)
                for i in range(4):
                    permuted=q.clone()
                    permuted[:,i]=q[:,i].roll(2,0)
                    alt,_=control(permuted,mean,keys)
                    err=(alt[:,i]-prob[:,i]).abs().max().item()
                    require(err==0,"masked query dependence")
                    record['query_mask_max']=max(record['query_mask_max'],err)
                record[label][name]=metrics(prob,weights,truth)
            for tag,center in (('raw',torch.zeros_like(mean)),('centered',mean)):
                control=Allocation('fixed')
                refs,idx=gallery(r,center,seed)
                prob,weights=control(r,center,refs)
                record[label][tag]=metrics(prob,weights,idx)
    record["seconds"]=time.perf_counter()-started
    output(report,record)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('model','cache','out','report'):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    run(a.model,a.cache,a.out,a.report)
