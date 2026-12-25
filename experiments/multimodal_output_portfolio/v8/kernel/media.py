"""Two independent media paths for a conditional energy score with event gradients."""
import json
import math
from pathlib import Path
import sys

import torch
import study as s
import bounded

MODES=('sampled','ordinary','bypass','constant')
WEIGHTS=(.5,1.,1.,.5,.5,.6,1.)
LABELS=('wave','spectrum','envelope','image','video','difference','motion')
LAMBDA=1.5


def features(a,i,v,im):
    spectrum=torch.fft.rfft(a.reshape(-1,16,64),norm='ortho').abs()
    rms=lambda x:torch.linalg.vector_norm(x,dim=-1)
    envelope=rms(a.reshape(-1,32,32))
    velocity=v[:,1:]-v[:,:-1]
    movement=rms(velocity.flatten(2))
    return [x.flatten(1) for x in (a,spectrum,envelope,i-im,v-im[:,None],velocity,movement)]


def magnitude(t):
    return t.square().sum(1).mean().sqrt()


def distance(u,v):
    return torch.linalg.vector_norm(u-v,dim=-1)


class Model(bounded.Bounded):
    def generate(self,x,rng):
        f,im,*ps=x
        z=self.encode(torch.zeros_like(f) if self.mode=='constant' else f)
        st=self.core.initial_state(len(f),content=z)
        outs,events,scores=[],[],[]
        for j,p in enumerate(ps):
            if self.mode=='constant':
                h=z+self.sense(torch.zeros_like(p)).tanh()
                aux={}
            else:
                h,st,aux=self.advance(z,st,p,j,rng)
            logits,a,i,v=(l(h) for l in self.heads)
            tau=(math.log(8)*torch.tanh(8*self.temp[j])).exp()
            t=(p.clamp_min(1e-9).log()/tau+.35*logits.tanh()).softmax(1)
            i=(im+.035*i.tanh().view_as(im)).clamp(0,1)
            v=(im[:,None]+.035*v.tanh().view(-1,4,3,16,16)).clamp(0,1)
            outs.append((t,.5*a.tanh(),i,v))
            events.append(st[0]['event'].mean())
            if 'kernel_log_mass' in aux:
                scores.append(aux['kernel_log_mass'])
        logmass=None if not scores or scores[0] is None else torch.cat(scores,1)
        return outs,torch.stack(events),logmass


class Metric:
    def __init__(self,fit):
        x,y=fit[:2]
        raw=features(*y[1:],x[1])
        self.scale=torch.stack([magnitude(r) for r in raw])
        self.factors=torch.tensor(WEIGHTS)/self.scale/math.sqrt(sum(w*w for w in WEIGHTS))

    def project(self,fields):
        return torch.cat([x*y for x,y in zip(fields,self.factors,strict=True)],dim=-1)

    def __call__(self,net,x,y,rng):
        twice=lambda t:tuple(torch.cat((u,u)) for u in t)
        im=x[1]
        n=len(im)
        outs,events,score=net.generate(twice(x),rng)
        target=self.project(features(*y[1:],im)).repeat(2,1)
        data=self.project(features(*(torch.cat([o[k] for o in outs]) for k in range(1,4)),im.repeat(6,1,1,1)))
        data=data.view(3,2*n,-1).transpose(0,1)
        fit=distance(data,target[:,None])
        spread=distance(data,data.roll(n,0))
        es=fit-.5*spread
        costs=torch.stack([s.loss(o,twice(y))[:,0] for o in outs],1)
        w=torch.tensor([.5,.25,.25])
        obj=((costs+LAMBDA*es)@w).mean()
        value=obj
        if score is not None:
            # Each of the two score terms sees the full pairwise distance.
            adv=costs.detach()+LAMBDA*fit.detach()
            adv=w*(adv-adv.roll(n,0)-LAMBDA*spread.detach())
            future=adv.flip(1).cumsum(1).flip(1)
            value=value+((score-score.detach())*future).sum(1).mean()
        assert torch.equal(value,obj)
        return value/3,(costs.detach()@w).mean().log()/s.GAMMA,events.detach()


def measure(outputs,y,im,metric):
    n=len(im)
    count=len(outputs)
    assert count%2==0
    target=features(*y[1:],im)
    pred=features(*(torch.cat([o[k] for o in outputs]) for k in range(1,4)),
                  im.repeat(count,1,1,1))
    errors=[magnitude(u-v.repeat(count,1))/magnitude(v) for u,v in zip(pred,target,strict=True)]
    levels=[magnitude(u)/magnitude(v) for u,v in zip(pred,target,strict=True)]
    x=metric.project(pred).view(count,n,-1)
    t=metric.project(target)
    fit=distance(x,t[None])
    spread=distance(x[::2],x[1::2])
    es=fit.mean(0)-.5*spread.mean(0)
    assert (es>=-1e-10).all()
    risk=torch.stack([s.loss(o,y) for o in outputs]).mean(0)
    return dict(es=float(es.mean()),fit=float(fit.mean()),spread=float(spread.mean()),
                levels=[float(z) for z in levels],errors=[float(z) for z in errors],
                risk=s.summarize(risk),combined=float(risk[:,0].mean()+LAMBDA*es.mean()))


@torch.no_grad()
def evaluate(net,panel,seed,metric):
    x,y,plans,people=panel
    im=x[1]
    n=len(im)
    rng=s.seedgen(410000+seed+n)
    count=s.REPEATS if net.mode in ('ordinary','sampled') else 2
    realized={'post':[],'pre':[],'shuffle':[]}
    for k in range(count):
        clocks,_,_=net.generate(x,rng)
        selected=bounded.choose(clocks,plans)
        for policy,q in selected.items():
            realized[policy].append(q)
        # Rotate residuals, preserving each request's visible face and text.
        # Rotate within speaker to avoid replacing the underlying identity.
        t,a,i,v=selected['post']
        indices=torch.arange(n)
        for sp in sorted(set(people)):
            mask=people==sp
            indices[mask]=indices[mask].roll(1)
        ii=((i-im)[indices]+im).clamp(0,1)
        vv=((v-im[:,None])[indices]+im[:,None]).clamp(0,1)
        realized['shuffle'].append((t,a[indices],ii,vv))
    return {k:measure(q,y,im,metric) for k,q in realized.items()}


def run(entry,root,prefix,ancestor,out):
    source=s.setup(entry,ancestor)
    out.mkdir(exist_ok=False)
    fit=s.data(root,prefix,'fit')
    metric=Metric(fit)
    result=dict(arms=MODES,seeds=s.SEEDS,evaluation={},training={},baseline={},
                labels=LABELS,scale=metric.scale.tolist(),weights=WEIGHTS,coefficient=LAMBDA)
    models={}
    for seed in s.SEEDS:
        result['training'][seed]={}
        for mode in MODES:
            net,info=s.train(source,mode,seed,fit,out,Model,metric)
            result['training'][seed][mode]=info
            models[seed,mode]=net
            print(seed,mode,info['history'][-1][1],info['seconds'],flush=True)
        assert len(set(v['initial'] for v in result['training'][seed].values()))==1
    for key in s.KEYS:
        group=s.data(root,prefix,key)
        (f,im,*ps),y,plans,_=group
        p=bounded.choose([(p,) for p in ps],plans)['post'][0]
        null=(p,torch.zeros_like(y[1]),im,im[:,None].expand(-1,4,-1,-1,-1))
        result['baseline'][key]=measure([null,null],y,im,metric)
        result['evaluation'][key]={}
        for seed in s.SEEDS:
            row={k:evaluate(models[seed,k],group,seed,metric) for k in MODES}
            result['evaluation'][key][seed]=row
            print(key,seed,[v['post']['es'] for v in row.values()],flush=True)
    (out/'media.json').write_text(json.dumps(result,allow_nan=False))
    print(s.digest(out/'media.json'))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
