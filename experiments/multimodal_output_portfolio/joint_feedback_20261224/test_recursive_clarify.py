"""Homogeneity, proper scores, flat-risk reduction and independent hard recursion."""
import math
import numpy as np
import torch
from clarify_control import World,require
from clarify_score import Score
from recursive_clarify import Recursive
from enumerate_clarify import enumerate_actions
from risk_curve import bound,SCHEDULES,STATIC,violation


def test():
    rng=np.random.default_rng(9145)
    errors=dict(euler=0.,gradient=0.,tangent_grad=0.,hessian=0.,hard=0.,
                static=0.,neutral=0.,static_score=0.,grad_truth=0.,fd=0.)
    def record(k,z):
        diff=float(z.detach().abs().max()) if torch.is_tensor(z) else float(np.max(np.abs(z)))
        require(math.isfinite(diff),'finite')
        errors[k]=max(errors[k],diff)
    low=math.inf
    cases=0
    for n,k in [(5,3),(7,12),(4,36)]:
        m=World(rng.integers(2,size=(n,k,4)),rng.integers(k//2+1,size=(n,k)))
        base=Score(m)
        rec=Recursive(m)
        p=torch.tensor(rng.dirichlet(np.full(k,2.),n),requires_grad=True)
        q=torch.tensor(rng.dirichlet(np.full(k,1.),n))
        w=torch.tensor(rng.normal(size=p.shape))*p.detach()
        for eta in (*SCHEDULES.values(),(0.,)*3,(2.,0.,1.)):
            cases+=n
            value,g,*_=rec.solve(p,eta)
            grad,=torch.autograd.grad(value.sum(),p,create_graph=True)
            record('gradient',grad-g)
            record('euler',value-(p*g).sum(1))
            h,=torch.autograd.grad((grad*w).sum(),p,retain_graph=True)
            v,=torch.autograd.grad((g*w).sum(),p,retain_graph=True)
            record('tangent_grad',h-v)
            z,=torch.autograd.grad((g*p.detach()).sum(),p,retain_graph=True)
            record('grad_truth',z)
            B=bound(eta,k)
            excess=(h*w).sum(1)-B*(w**2/p).sum(1)
            record('hessian',excess.clamp_min(0))
            epsilon=1e-5
            def slope(sign):
                return rec.solve(p.detach()+sign*epsilon*w,eta,explicit=False)[0]
            record('fd',(slope(1)-slope(-1))/(2*epsilon)-(w*g).sum(1))
            truth=rec.solve(q,eta,explicit=False)[0]
            # The bound compensates possible convexity. No strict log term needed for this check.
            gap=(q*g).sum(1)-truth+B*(q*(q.log()-p.log())).sum(1)
            low=min(low,float(gap.detach().min()))
            opts=enumerate_actions(m,p.detach().numpy(),eta)[1]
            hard=rec.solve(p.detach(),eta,beta=math.inf,explicit=False)[0]
            record('hard',hard-torch.tensor(opts.min(-1)))
            if eta==STATIC:
                old=base.plan(p,True)
                record('static',value+1-old[2])
                record('static_score',(q*g).sum(1)+1-base.charge(old,q,True))
                record('static',opts-m.freeze(p.detach().numpy())[1]+1)
            if eta==(0.,)*3:
                record('neutral',opts-m.freeze(p.detach().numpy(),True)[1])
    require(max(errors.values())<1e-7 and low>=-1e-10,'consistency')
    return dict(errors=errors,checks=cases,minimum_regret=low,violation=violation(),
                compensation={k:bound(v,36) for k,v in SCHEDULES.items()})


if __name__=='__main__':
    print(test())
