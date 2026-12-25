"""Proper differentiable score with a coherent (variable size) event response."""
import math
import torch
from proper import respond,penalty
from soft_control import KEYS,STOP,child,buy,legal
from clarify_control import HIST,World
from action_metrics import require

require(HIST==KEYS,'history convention')


class Score:
    def __init__(self,world):
        self.valid=torch.tensor(world.compatible)
        self.pay=torch.exp(-torch.tensor(world.gain,dtype=torch.double))

    def plan(self,p,regular,beta=24.):
        local=p[:,None,:]*self.valid
        mass=local.sum(-1)
        norm=torch.where(mass>0,mass,1.)
        answers,stop=respond((local@self.pay)/norm[...,None],beta,regular)
        stop=stop*STOP
        actions={}
        value={}
        for h,(mask,s) in reversed(list(enumerate(KEYS))):
            if mask.bit_count()==2:
                value[h]=stop[:,h]
                continue
            choices=[stop[:,h]]
            for j in legal(mask)[1:]:
                a,b=child(mask,s,j,0),child(mask,s,j,1)
                expected=(mass[:,a]*value[a]+mass[:,b]*value[b])/norm[:,h]
                choices.append(buy(mask,j)*expected)
            actions[h],value[h]=respond(torch.stack(choices,-1),beta,regular)
        return answers,actions,math.exp(32/256)*value[0]

    def charge(self,planned,p,regular,beta=24.,reference=None):
        # p is the true law for a theoretical check or a one-hot observation for fitting.
        ans,actions,_=planned
        local=p[:,None,:]*self.valid
        mass=local.sum(-1)
        base=((local@self.pay)*ans).sum(-1) if reference is None else torch.zeros_like(mass)
        if regular:
            base=base+mass*penalty(ans,beta,None if reference is None else reference[0])
        now=base*STOP
        value={}
        for h,(mask,s) in reversed(list(enumerate(KEYS))):
            if mask.bit_count()==2:
                value[h]=now[:,h]
                continue
            options=[now[:,h]]
            for j in legal(mask)[1:]:
                a,b=child(mask,s,j,0),child(mask,s,j,1)
                options.append((value[a]+value[b])*buy(mask,j))
            total=(actions[h]*torch.stack(options,-1)).sum(-1)
            if regular:
                ref=None if reference is None else reference[1][h]
                total=total+mass[:,h]*penalty(actions[h],beta,ref)
            value[h]=total
        return math.exp(32/256)*value[0]

    def objective(self,p,target,w,criterion):
        likelihood=-w@p.gather(1,target[:,None]).squeeze(1).log()
        if criterion=='likelihood':
            return likelihood
        regular=criterion=='proper'
        obs=torch.nn.functional.one_hot(target,p.size(1)).double()
        cost=w@self.charge(self.plan(p,regular),obs,regular)
        return cost+.02*likelihood if regular else cost.log()


def test():
    import numpy as np
    rng=np.random.default_rng(118)
    worst=tower=identity=grad=0.
    for k in [2,5,12,36]:
        n=6
        x=World(rng.integers(2,size=(n,k,4)),rng.integers(max(k//2,1),size=(n,k)))
        a=Score(x)
        flat=torch.randn(n,k,dtype=torch.double,generator=torch.Generator().manual_seed(45+k),
                           requires_grad=True)
        p=flat.softmax(-1)
        truth=p.detach()
        q=torch.tensor(rng.dirichlet(np.ones(k),size=n))
        for reg in (False,True):
            honest=a.plan(p,reg)
            tower=max(tower,float((a.charge(honest,p,reg)-honest[2]).detach().abs().max()))
        s=a.charge(honest,truth,True)
        g,=torch.autograd.grad(s.sum(),flat)
        grad=max(grad,float(g.abs().max()))
        other=a.plan(q,True)
        gap=a.charge(other,truth,True)-s.detach()
        regret=a.charge(other,truth,True,reference=honest)
        identity=max(identity,float((gap-regret).abs().max().detach()))
        hard=x.freeze(truth.numpy())[1].min(1)
        smooth=a.plan(truth,False,beta=1e10)[2].numpy()
        worst=max(worst,float(abs(hard-smooth).max()))
    require(max(grad,tower,identity)<1e-12 and worst<1e-8,'proper score')
    return dict(events=24,gradient=grad,tower=tower,identity=identity,hard=worst)


if __name__=='__main__':
    print(test())
