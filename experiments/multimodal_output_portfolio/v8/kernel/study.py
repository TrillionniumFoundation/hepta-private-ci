"""GRID three-clock experiment using the original dual sampled core with V5 gradients."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch import nn

import frozen

V7=Path(__file__).resolve().parents[2]/'v7'
sys.path.insert(0,str(V7))

from joint import SEEDS, GAMMA, loss, summarize, digest
from prefix_train import first, reveal, targets, configure, select_rows
from feedback import mid, rank
from portfolio import entropy, public_order

KEYS=('evaluation','external','replica')
ARMS=('mean','ordinary','sampled')
STEPS=120
REPEATS=16
DT=(1.,.25,.25)


def setup(entry,ancestor):
    configure()
    sampled,mean=frozen.load(entry)
    assert digest(ancestor)==frozen.ANCESTOR
    blob=torch.load(ancestor,weights_only=True,map_location='cpu')
    cfg=blob['config']
    assert (cfg['width'],cfg['depth'],cfg['mode'],cfg['boundary'])==(32,1,'dual','direct')
    state={k[5:]:v.double() for k,v in blob['model'].items() if k.startswith('core.')}
    return sampled,mean,state


def seedgen(seed):
    return torch.Generator().manual_seed(seed)


def make_order(data,speakers):
    ids=[]
    for sp in sorted(set(speakers)):
        j=torch.tensor(np.flatnonzero(speakers==sp))
        assert len(j)%16==0
        ids.extend(j[public_order(data[j],True)].tolist())
    return torch.tensor(ids)


def selections(inp,ppl):
    f,im,e,m,_=inp
    o=make_order(f,ppl)
    buy=rank(1-e[o].amax(1),torch.ones(len(f),dtype=torch.bool),8)
    pre=rank(entropy(e[o]),buy,4)
    mid_score=torch.zeros(len(f))
    mid_score[buy]=entropy(m[o[buy]])
    post=rank(mid_score,buy,4)
    return {k:(buy.long()+v.long())[o.argsort()] for k,v in [('pre',pre),('post',post)]}


def data(root,prefix,key):
    # No second/third-clock information enters the initial observation.
    f,im,e=first(root,prefix,key)
    n=len(f)
    m=mid(root,key,range(n))
    l=reveal(root,key,range(n))[3]
    x=(f,im,e,m,l)
    people=np.array([r['speaker'] for r,c in select_rows(root,key)])
    return x,targets(root,key),selections(x,people),people


class Network(nn.Module):
    def __init__(self,source,mode):
        super().__init__()
        sampled,mean,state=source
        self.mode=mode
        self.encode=nn.Sequential(nn.Linear(4868,32),nn.LayerNorm(32),nn.Tanh())
        self.sense=nn.Linear(16,32)
        self.heads=nn.ModuleList(nn.Linear(32,n) for n in (16,1024,768,3072))
        self.temp=nn.Parameter(torch.zeros(3))
        cls=mean if mode=='mean' else sampled
        self.core=cls(32,1,'ordinary' if mode=='ordinary' else 'dual','direct')
        self.core.load_state_dict(state,strict=True)

    def advance(self,z,state,p,j,rng,innovations=None):
        inp=z+self.sense(p).tanh()
        if self.mode=='mean':
            return self.core.step(inp,state,dt=DT[j])
        return self.core.step(inp,state,dt=DT[j],generator=rng,innovations=innovations)

    def decode(self,h,im,p,j):
        logits,a,i,v=(l(h) for l in self.heads)
        tau=(np.log(2)*self.temp[j].tanh()).exp()
        t=(p.clamp_min(1e-9).log()/tau+.6*logits).softmax(1)
        i=(im+.06*i.tanh().view_as(im)).clamp(0,1)
        v=(im[:,None]+.06*v.tanh().view(-1,4,3,16,16)).clamp(0,1)
        return t,.25*a.tanh(),i,v

    def forward(self,inp,y,rng):
        f,im,*ps=inp
        z=self.encode(f)
        st=self.core.initial_state(len(f),content=z)
        records=[]
        for j,p in enumerate(ps):
            h,st,aux=self.advance(z,st,p,j,rng)
            if j==0:
                initial=self.decode(h,im,p,j)
                out=initial
            else:
                out=self.decode(h,im,p,j)
            all_heads=loss(out,y)
            locked=loss((out[0],*initial[1:]),y)
            event=st[0]['event'].mean()
            score=aux.get('kernel_log_mass')
            records.append((all_heads,locked,event,score))
        all_heads,locked,events,scores=zip(*records)
        mass=None if scores[0] is None else torch.cat(scores,dim=1)
        return torch.stack(all_heads,1),torch.stack(locked,1),torch.stack(events),mass


def objective(net,x,y,rng):
    # Each request has two independent complete paths with a shared target.
    # An unbiased gradient for the mean exponential moment scaled by 1/3.
    # This avoids using a random reciprocal moment as an unbiased score weight.
    n=len(x[0])
    repeat=1 if net.mode=='mean' else 2
    twice=lambda xs:tuple(v.repeat((repeat,)+(1,)*(v.ndim-1)) for v in xs)
    scores,_,events,logmass=net(twice(x),twice(y),rng)
    wm=scores[:,:,0]*torch.tensor([.5,.25,.25])
    objective=wm.sum(1).mean()
    surrogate=objective
    if logmass is not None:
        future=wm.detach().flip(1).cumsum(1).flip(1)
        center=future.roll(n,0)
        correction=((logmass-logmass.detach())*(future-center)).sum(1).mean()
        surrogate=surrogate+correction
    assert torch.equal(surrogate,objective)
    return surrogate/3, objective.detach().log()/GAMMA, events.detach()


def train(source,key,seed,fit,out,factory=Network,criterion=objective):
    torch.manual_seed(seed)
    net=factory(source,key)
    initial=signature(net)
    x,y=fit[:2]
    rng=seedgen(seed+10000)
    opt=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.002)
    history=[]
    start=time.monotonic()
    for t in range(1,STEPS+1):
        opt.zero_grad()
        f,r,events=criterion(net,x,y,rng)
        f.backward()
        norm=nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        if t in (1,40,80,STEPS):
            history.append([t,r.item(),events.tolist(),norm.item()])
        opt.step()
    ref=source[2]
    changed={k:float((v-ref[k]).abs().max()) for k,v in net.core.state_dict().items()}
    path=out/f'{key}-{seed}.pt'
    rec=dict(model=net.state_dict(),optimizer=opt.state_dict(),rng=rng.get_state(),seed=seed,
             mode=key,steps=STEPS)
    torch.save(rec,path)
    other=factory(source,key)
    carry=torch.load(path,map_location='cpu',weights_only=True)
    other.load_state_dict(carry['model'],strict=True)
    assert signature(other)==signature(net) and torch.equal(rng.get_state(),carry['rng'])
    return other.eval(),dict(initial=initial,trained=signature(net),checkpoint=digest(path),
        core_max_delta=max(changed.values()),core_changed=sum(j>0 for j in changed.values()),
        parameters=sum(p.numel() for p in net.parameters()),history=history,
        seconds=round(time.monotonic()-start,3))


def signature(net):
    h=hashlib.sha256()
    for k,v in sorted(net.state_dict().items()):
        h.update(k.encode())
        h.update(v.numpy().tobytes())
    return h.hexdigest()


@torch.no_grad()
def evaluate(net,panel,seed):
    x,y,plans,people=panel
    n=len(people)
    repeat=1 if net.mode=='mean' else REPEATS
    rng=seedgen(410000+seed+n)
    records={k:[] for k in ('all_pre','all_post','locked_pre','locked_post','uniform')}
    event=[]
    for _ in range(repeat):
        full,lock,events,_=net(x,y,rng)
        for policy,which in plans.items():
            records['all_'+policy].append(full[torch.arange(n),which])
            records['locked_'+policy].append(lock[torch.arange(n),which])
        records['uniform'].append(.5*full[:,0]+.25*full[:,1]+.25*full[:,2])
        event.append(events)
    def summarize_series(items):
        m=torch.stack(items)
        moment=m.mean(0)
        return dict(values=summarize(moment),
                speaker_moments=[moment[people==s,0].mean().item() for s in sorted(set(people))],
                path_risk=[float(v[:,0].mean().log()/GAMMA) for v in items])
    return dict(n=n,replicates=repeat,events=torch.stack(event).mean(0).tolist(),
                summaries={k:summarize_series(v) for k,v in records.items()})


def run(entry,root,prefix,ancestor,out):
    source=setup(entry,ancestor)
    out.mkdir(exist_ok=False)
    fit=data(root,prefix,'fit')
    result=dict(core=frozen.CORE,interval=frozen.INTERVAL,ancestor=frozen.ANCESTOR,
                torch=str(torch.__version__),steps=STEPS,seeds=SEEDS,arms=ARMS,
                dt=DT,fields=['risk','text_probability','audio','image','video','image_difference'],
                training={},evaluation={})
    def save():
        (out/'summary.json').write_text(json.dumps(result,allow_nan=False))
    models={}
    for seed in SEEDS:
        result['training'][seed]={}
        for mode in ARMS:
            net,info=train(source,mode,seed,fit,out)
            models[seed,mode]=net
            result['training'][seed][mode]=info
            print(seed,mode,info['seconds'],info['history'][-1],flush=True)
            save()
        assert len(set(v['initial'] for v in result['training'][seed].values()))==1
    covered=set(fit[3])
    for key in KEYS:
        group=data(root,prefix,key)
        assert not covered.intersection(group[3])
        covered.update(group[3])
        result['evaluation'][key]={}
        for seed in SEEDS:
            result['evaluation'][key][seed]={}
            for mode in ARMS:
                r=evaluate(models[seed,mode],group,seed)
                result['evaluation'][key][seed][mode]=r
                print(key,seed,mode,r['summaries']['all_post']['values'][:2],flush=True)
                save()
    print('summary',digest(out/'summary.json'),flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
