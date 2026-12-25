"""Test the score, event timing, memory, cap and single-layer interface on synthetic data."""
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

import renewal as r
from adapter import ImmediateReset

BATCH=4096
DRAWS=65536
SEED=975321


def rng(seed):
    return torch.Generator().manual_seed(seed)


def stats(values,reference):
    observed=values.mean(0)
    se=values.std(0)/len(values)**.5
    z=float(((observed-torch.as_tensor(reference)).abs()/se.clamp_min(1e-15)).max())
    assert z<6,z
    return dict(mean=observed.tolist(),se=se.tolist(),max_z=z)


def quadrature(row,K):
    p=torch.tensor(row['parameters'],requires_grad=True)
    x,b,m,s,t,r0,lam=p
    q,w=map(torch.as_tensor,np.polynomial.legendre.leggauss(128))
    g=b-r0
    with torch.no_grad():
        end=1.+(b-x+(m*t).abs()+13*s*t.sqrt())/g
        u=torch.cat(((q+1)/2,1+(q+1)*(end-1)/2))
        weight=torch.cat((w,w*(end-1)))/2
    n=torch.arange(K+1)[:,None]
    mass=r.joint_log_density(x,b,m,s,t,r0,n,u).exp()*weight
    F=.7*(b-g*u)+.33*n+.12*(n>=2)
    value=(mass*F).sum()
    gradient=torch.autograd.grad(value,p)[0]
    err=float((gradient-torch.tensor(row['gradient'][0])).abs().max())
    assert err<1e-8
    return dict(gradient=gradient.tolist(),gradient_error=err,value=float(value.detach()))


def estimate(row,seed,clock):
    par=torch.tensor(row['parameters'])
    stream=rng(seed)
    stats_val=[]
    gradients=[]
    scores=[]
    events=0
    ordered=clock=='timed'
    ref=row['expected']
    for _ in range(DRAWS//BATCH):
        X=par.repeat(BATCH,1).requires_grad_()
        x,b,mu,sigma,T,reset,decay=X.T
        args=(x,b,mu,sigma,T,reset)
        if ordered:
            z=r.timed(*args,decay,generator=stream)
        else:
            z=r.marginal(*args,gaussian=torch.randn(BATCH,generator=stream),
                         uniform=torch.rand(BATCH,generator=stream))
        events=max(events,int(z.count.max()))
        n=z.count.double()
        many=(n>=2).double()
        f=.7*z.voltage+.33*n+.12*many
        seq=[n,z.voltage,many]
        if ordered:
            f=f+.17*z.memory
            seq.extend([(z.first_fraction.ge(0)&z.first_fraction.le(.5)).double(),z.memory])
        seq.append(f)
        stats_val.append(torch.stack(seq,1).detach())
        estimator=r.surrogate(f,z.log_density,torch.full_like(f,ref[-1 if ordered else -2]))
        scores.append(torch.autograd.grad(z.log_density.sum(),X,retain_graph=True)[0])
        gradients.append(torch.autograd.grad(estimator.sum(),X)[0])
    target=ref[:5]+ref[-1:] if ordered else ref[:3]+[ref[-2]]
    return dict(moments=stats(torch.cat(stats_val),target),
                gradient=stats(torch.cat(gradients),row['gradient'][int(ordered)]),
                score=stats(torch.cat(scores),torch.zeros(7)),max_count=events)


@torch.no_grad()
def subdivision(row,seed):
    p=torch.tensor(row['parameters'])
    x,b,m,s,t,v,lam=p
    g=rng(seed)
    A=r.timed(x.expand(DRAWS),b,m,s,t/3,v,lam,generator=g)
    B=r.timed(A.voltage,b,m,s,2*t/3,v,lam,generator=g)
    total=A.count+B.count
    adaptation=A.memory*(-2*t*lam/3).exp()+B.memory
    return stats(torch.stack((total,B.voltage,adaptation),1),
                 [row['expected'][j] for j in (0,1,4)])


class Toy(ImmediateReset,nn.Module):
    def __init__(self,clock,width):
        super().__init__()
        self.mode='sampled'
        self.clock=clock
        self.sense=nn.Linear(16,width)
        self.core=nn.Module()
        self.core.layers=nn.ModuleList([nn.Module()])
        a=self.core.layers[0]
        a.norm=nn.LayerNorm(width)
        a.channel_gates=nn.Linear(2*width,2*width)
        for k in ('drift_input','content_input','content_state','output'):
            setattr(a,k,nn.Linear(width,width))
        a.drift_bias=nn.Parameter(torch.full((width,),.64))
        for k in ('recovery','regeneration','adaptation','adaptation_decay',
                  'diffusion','boundary','content_rate'):
            setattr(a,'raw_'+k,nn.Parameter(torch.full((width,),-.45)))


def smoke(clock):
    torch.manual_seed(5111)
    g=rng(802)
    n,d=64,32
    model=Toy(clock,d)
    z=torch.randn((n,d),requires_grad=True)
    state=[dict(content=z.tanh(),voltage=torch.zeros_like(z),
                adaptation=torch.zeros_like(z),event=torch.zeros_like(z))]
    ll=0.
    counts=[]
    for j in range(3):
        p=torch.randn(n,16).softmax(1)
        h,state,aux=model.advance(z,state,p,j,g)
        ll=ll+aux['kernel_log_mass'][:,0]
        counts.append([int((aux['count']>0).sum()),int((aux['count']>=2).sum())])
    f=h.tanh().mean(1)+.3*state[0]['voltage'].mean(1)+.2*state[0]['adaptation'].mean(1)
    obj=r.surrogate(f,ll,f.roll(1)).mean()
    obj.backward()
    grads=torch.cat([v.grad.flatten() for v in [z,*model.parameters()]])
    assert grads.isfinite().all() and grads.norm()>0
    return dict(counts=counts,value=float(obj.detach()),gradient_norm=float(grads.norm()))


def fail_closed():
    p=torch.tensor([0.,.5,500.,.2,1.,0.,.3])
    try:
        r.timed(*p,generator=rng(SEED),max_hits=1)
    except OverflowError:
        return True
    raise AssertionError('the event ceiling silently discarded a tail')


def run(file):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    ref=json.loads(file.read_bytes())
    result=dict(torch=str(torch.__version__),seed=SEED,draws=DRAWS,
                sub_batch=BATCH,cap_rejection=fail_closed(),
                smoke={mode:smoke(mode) for mode in ('count','timed')},cases=[])
    for j,row in enumerate(ref['rows']):
        result['cases'].append(dict(count=estimate(row,SEED+j,'count'),
            timed=estimate(row,SEED+100+j,'timed'),quadrature=quadrature(row,ref['limit']),
            subdivision=subdivision(row,SEED+200+j)))
    print(json.dumps(result,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    run(Path(__file__).with_name('reference.json'))
