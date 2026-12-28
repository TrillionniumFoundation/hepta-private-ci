"""Second GRID run with bounded text correction and direct CTC controls."""
import json
import math
from pathlib import Path
import sys

import torch
from torch.nn import functional as F

import study as s
from replay import reference

MODES=(*s.ARMS,'bypass')


class Bounded(s.Network):
    def decode(self,h,im,p,j):
        logits,a,i,v=(l(h) for l in self.heads)
        tau=(math.log(8)*torch.tanh(8*self.temp[j])).exp()
        t=(p.clamp_min(1e-9).log()/tau+.35*logits.tanh()).softmax(1)
        i=(im+.02*i.tanh().view_as(im)).clamp(0,1)
        v=(im[:,None]+.02*v.tanh().view(-1,4,3,16,16)).clamp(0,1)
        return t,.08*a.tanh(),i,v

    def advance(self,z,state,p,j,rng,innovations=None):
        if self.mode=='bypass':
            return z+self.sense(p).tanh(),state,{}
        return super().advance(z,state,p,j,rng,innovations)


def hard(p):
    return F.one_hot(p.argmax(1),16).double()


def choose(clocks,plans):
    grid=[torch.stack(u,1) for u in zip(*clocks,strict=True)]
    return {k:[x[torch.arange(len(q)),q] for x in grid] for k,q in plans.items()}


def baseline(panel):
    (f,im,*ps),y,plans,people=panel
    media=(torch.zeros_like(y[1]),im,im[:,None].expand(-1,4,-1,-1,-1))
    previous=choose([(p,*media) for p in ps],plans)
    result={}
    for name,(p,*_) in previous.items():
        result[name]=s.summarize(s.loss((p,*media),y))
        result[name+'_hard']=s.summarize(s.loss((hard(p),*media),y))
    return result


@torch.no_grad()
def compare(net,panel,seed):
    (f,im,*ps),y,plans,people=panel
    n=len(f)
    z=net.encode(f)
    rng=s.seedgen(410000+seed+n)
    repeat=s.REPEATS if net.mode in ('sampled','ordinary') else 1
    records={}
    effect=[]
    for _ in range(repeat):
        st=net.core.initial_state(n,content=z)
        renewed=st[0]
        clocks=[]
        clocks_new=[]
        prior=[]
        for j,p in enumerate(ps):
            h,st,aux=net.advance(z,st,p,j,rng)
            clocks.append(net.decode(h,im,p,j))
            temp=(math.log(8)*torch.tanh(8*net.temp[j])).exp()
            prior.append(((p.clamp_min(1e-9).log()/temp).softmax(1),))
            if net.mode=='sampled':
                alt,renewed,_=reference(net,z,p,s.DT[j],renewed,aux['trace'][0],True)
                clocks_new.append(net.decode(alt,im,p,j))
        latest=choose(clocks,plans)
        p,a,i,v=latest['post']
        cases={'post':latest['post'],'pre':latest['pre'],'hard':(hard(p),a,i,v),
               'locked':(p,*clocks[0][1:]),'ctc_temperature':(*choose(prior,plans)['post'],a,i,v)}
        if net.mode=='sampled':
            q=choose(clocks_new,plans)['post']
            cases['renew']=q
            effect.append([int((p.argmax(1)!=q[0].argmax(1)).sum()),
                           float((p-q[0]).abs().max())])
        for name,out in cases.items():
            records.setdefault(name,[]).append(s.loss(out,y))
    values={name:torch.stack(seq).mean(0) for name,seq in records.items()}
    return dict(results={name:s.summarize(val) for name,val in values.items()},
                speaker_moments=[float(values['post'][people==sp,0].mean()) for sp in sorted(set(people))],
                replicates=repeat,renewal_top1_changes=sum(u for u,v in effect),
                renewal_max_text_change=max([v for u,v in effect],default=0.))


def run(entry,root,prefix,ancestor,out):
    source=s.setup(entry,ancestor)
    out.mkdir(exist_ok=False)
    fit=s.data(root,prefix,'fit')
    result=dict(arms=MODES,seeds=s.SEEDS,evaluation={},training={},baseline={})
    models={}
    for seed in s.SEEDS:
        result['training'][seed]={}
        for mode in MODES:
            net,info=s.train(source,mode,seed,fit,out,Bounded)
            info['temperatures']=(math.log(8)*(8*net.temp.detach()).tanh()).exp().tolist()
            result['training'][seed][mode]=info
            models[seed,mode]=net
            print(seed,mode,info['history'][-1][1],info['temperatures'],flush=True)
        assert len(set(v['initial'] for v in result['training'][seed].values()))==1
    for key in s.KEYS:
        group=s.data(root,prefix,key)
        result['baseline'][key]=baseline(group)
        result['evaluation'][key]={}
        for seed in s.SEEDS:
            row={k:compare(models[seed,k],group,seed) for k in MODES}
            result['evaluation'][key][seed]=row
            print(key,seed,[v['results']['post'][0] for v in row.values()],flush=True)
    (out/'bounded.json').write_text(json.dumps(result,allow_nan=False))
    print(s.digest(out/'bounded.json'))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
