from fractions import Fraction as F
from functools import lru_cache
import numpy as np
from scipy.optimize import minimize
from ..direct_repeated.study import check
from ..direct_cancel_dual.solve import solve as single,simplex,SCALE
from ..direct_cancel_pair.bound import payoff
from .game import rows,scores,upper,verify


GOAL = F(1,10**6)


def numerical(game,size,warm,base):
    b = np.array([x[0] for x in game],dtype=float)
    weights = np.array([x[1] for x in game],dtype=float)
    y = np.eye(3)[[x[2] for x in game]]
    flag = np.zeros(len(game))
    flag[:size] = 1
    def residual(x):
        q = x[:8].reshape((4,2))
        q = np.column_stack([q,1-q.sum(axis=1)])
        return q[None,:,:]-y[:,None,:]
    def constraints(x):
        delta = residual(x)
        values = b-flag*x[-1]-(weights*(delta*delta).sum(axis=2)).sum(axis=1)
        return np.r_[values,1-x[:8].reshape(4,2).sum(axis=1)]
    extra = np.zeros((4,9))
    for i in range(4):
        extra[i,2*i:2*i+2] = -1
    def jac(x):
        delta = residual(x)
        grad = -2*weights[:,:,None]*(delta[:,:,:2]-delta[:,:,2:])
        return np.vstack([np.column_stack([grad.reshape((-1,8)),-flag]),extra])
    bounds = []
    for i in range(4):
        bounds.extend([(0.,1.),(0.,0.) if base or i else (0.,1.)])
    bounds.append((None,None))
    initial = np.array([*[t for v in warm for t in v[:2]],0.],dtype=float)
    initial[-1] = min(constraints(initial)[:size])
    target = np.r_[np.zeros(8),-1.]
    ans = minimize(lambda x:-x[-1],initial,jac=lambda x:target,method="SLSQP",bounds=bounds,
                   constraints=[dict(type="ineq",fun=constraints,jac=jac)],options=dict(ftol=1.e-13,maxiter=200))
    T = tuple(simplex((a,b,1-a-b)) for a,b in ans.x[:8].reshape((4,2)))
    w = simplex(ans.multipliers[:size])+tuple(F(round(max(0.,float(t))*SCALE),SCALE)
                                             for t in ans.multipliers[size:len(game)])
    return T,w,int(ans.status),int(ans.nit)


def repair(game,size,initial,proposal):
    good = scores(game,initial)
    trial = scores(game,proposal)
    e = F(0)
    for start,end in zip(good[size:],trial[size:]):
        check(start>0,"initial slack")
        if end<=0:
            share = -end/(start-end)
            e = max(e,F(int(share*SCALE)+1,SCALE))
    out = tuple(tuple(a*e+b*(1-e) for a,b in zip(u,v)) for u,v in zip(initial,proposal))
    s = scores(game,out)
    check(all(t>0 for t in s[size:]),"repair")
    return out,e


@lru_cache(maxsize=8192)
def solve(prior,base,m,p,one,unconstrained):
    B = one[1][:2]
    rows0,flags = [],[]
    unknown = 0
    for i,v in enumerate(B):
        a = single(v,base or i==1,m-1)
        flags.append(F(int(a["lower"]>p)))
        rows0.extend(a["policy"][1:])
        unknown += int(a["lower"]<=p<a["upper"])
    rates,T0 = tuple(flags),tuple(rows0)
    game,size = rows(prior,base,m,p,B,rates)
    nested = verify(prior,base,m,p,B,rates,game,size,T0)
    check(nested>=min(payoff(prior,base,m,p,one)),"nested")
    baseline = scores(game,T0)[:size]
    worst = baseline.index(min(baseline))
    weights = tuple(F(int(i==worst)) for i in range(len(game)))
    bound = upper(game,size,weights)
    low,T = nested,T0
    status,steps,e = -1,0,F(0)
    if bound-low>GOAL/100 and any(rates) and m>2:
        proposal,w,status,steps = numerical(game,size,T0,base)
        out,e = repair(game,size,T0,proposal)
        value = verify(prior,base,m,p,B,rates,game,size,out)
        prior_bound = upper(game,size,w)
        if value>low:
            low,T = value,out
        if prior_bound<bound:
            bound,weights = prior_bound,w
    check(upper(game,size,weights)==bound and low<=bound,"dual")
    high = unconstrained if unknown else min(bound,unconstrained)
    check(low<=high,"unconstrained inclusion")
    return dict(policy=(rates,B+T),lower=low,upper=high,nested=nested,active=sum(flags),weights=weights,
                ambiguous=unknown,status=status,steps=steps,mixing=e)
