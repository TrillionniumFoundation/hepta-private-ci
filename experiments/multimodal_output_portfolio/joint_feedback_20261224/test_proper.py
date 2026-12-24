"""Numerical tests for proper scoring, Bellman envelopes, and uncorrected bias."""
import json
import math
from pathlib import Path

import torch
from proper import policy,score,objective
from soft_control import plan
from semantic_fit import integrate
from window_control import schedule,require


def run(dest):
    torch.manual_seed(100013)
    torch.set_num_threads(1)
    n=32
    z=torch.randn(n,256,dtype=torch.double)
    p=z.softmax(-1).reshape(n,16,16)
    q=torch.randn_like(z).softmax(-1).reshape(n,16,16)
    q[:16]=torch.eye(256)[::17].reshape(16,16,16)
    true=policy(q,True)
    reported=policy(p,True)
    correct=score(true,q,True)
    other=score(reported,q,True)
    regret=other-correct
    decomp=score(reported,q,True,reference=true)
    tower=(correct-true[2]).abs().max().item()
    identity=(regret-decomp).abs().max().item()
    certified=torch.as_tensor(schedule(q.numpy())['value'])
    gap=correct-certified
    original=plan(p)
    r=policy(p,False)
    old=max((score(r,q,False)-integrate(original,q)).abs().max().item(),
         (original[2]-r[2]).abs().max().item())
    require(min(regret.min().item(),gap.min().item())>=-1e-13,"minimum")
    require(gap.max().item()<=math.exp(.25)*math.log(5*4*16)/24+1e-12,"envelope")
    require(max(tower,identity,old)<1e-12,"identity")
    projections={}
    for a in (False,True):
        for b in (False,True):
            v=z.clone().requires_grad_(True)
            def f(x):
                return objective(x,p/n,a,b)[0]
            g,=torch.autograd.grad(f(v),v)
            norm=g.norm().item()
            if a and b:
                require(norm<1e-13,"truthful report")
            else:
                require(norm>1e-7,"detect local misreporting")
            projections[str(int(a))+str(int(b))]=norm
    v=z.clone().requires_grad_(True)
    def f(x):
        return objective(x,q/n,True,True)[0]
    g,=torch.autograd.grad(f(v),v)
    h=g/g.norm()
    step=1e-5
    fd=abs((f(z+h*step)-f(z-step*h)).item()/(2*step)-g.norm().item())
    require(fd<1e-8,"derivative")
    # For two terminal decisions, a truthful interior report with a unique better answer.
    # The standard non-regularized response score strictly decreases when sharpening.
    t=torch.tensor([.7,.3],dtype=torch.double)
    def simple(r):
        losses=torch.tensor([1.,math.exp(-.125)],dtype=torch.double)
        cost=losses[0]+(losses[1]-losses[0])*t
        prob=(-24*(losses[0]+(losses[1]-losses[0])*r)).softmax(-1)
        return float(prob@cost)
    change=simple(torch.tensor([.71,.29],dtype=torch.double))-simple(t)
    require(change<0,"witness")
    result=dict(laws=n,singular=16,tower=tower,identity=identity,original_error=old,
       minimum_regret=regret.min().item(),maximum_entropy_gap=gap.max().item(),
       gradient_at_truth=projections,derivative_error=fd,sharpening_loss_delta=change)
    print(result)
    if dest:
        with dest.open('x') as f0:
            print(json.dumps(result,sort_keys=True,allow_nan=False,indent=2),file=f0)


if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
