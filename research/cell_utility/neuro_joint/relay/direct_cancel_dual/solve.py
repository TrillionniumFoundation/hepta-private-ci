"""Numerical proposals are evaluated and ordered by exact certificates."""
from functools import lru_cache
from fractions import Fraction as F
import numpy as np
from scipy.optimize import minimize
from ..direct_repeated.study import check
from ..direct_cancel_guard.guard import feasible,project
from ..direct_cancel_coin.policy import best,after
from .bound import UNIT,extremes,truth,guarantees,upper,verify

SCALE = 1<<40
GOAL = F(1,10**7)


def simplex(x):
    """Recover positive mass and use largest remainder with a fixed tie order."""
    v = np.array(x,dtype=float)
    check(np.isfinite(v).all(),"finite")
    v = np.maximum(v,0)
    if v.sum()==0:
        v.fill(1)
    integers = v*(SCALE/v.sum())
    parts = np.floor(integers).astype(np.int64)
    left = SCALE-int(parts.sum())
    check(0<=left<=len(v),"roundoff")
    parts[np.argsort(parts-integers,kind="stable")[:left]] += 1
    return tuple(F(int(n),SCALE) for n in parts)


def numerical(prior,base,m,policy):
    """Run SLSQP in three free forecast coordinates and a lower-bound variable."""
    target = np.array([truth(base,r) for r in extremes(m)])
    weights = np.array(extremes(m),dtype=float)/m
    e = np.eye(3)[target]
    baseline = ((e-np.array(prior,dtype=float))**2).sum(axis=1)

    def constraints(x):
        a,b,c,t = x
        delta = np.array([a,b,1-a-b])-e
        alt = np.array([c,0,1-c])-e
        loss = weights[:,1]*np.sum(delta*delta,axis=1)+weights[:,2]*np.sum(alt*alt,axis=1)
        return np.r_[baseline-loss-t,1-a-b]

    def jac(x):
        a,b,c,t = x
        d = 1-a-b
        f = -2*weights[:,1]
        g = -2*weights[:,2]
        matrix = np.stack([f*(a-d-e[:,0]+e[:,2]),f*(b-d-e[:,1]+e[:,2]),
                           g*(2*c-1-e[:,0]+e[:,2]),np.full(5,-1.)],axis=1)
        return np.vstack([matrix,[-1.,-1.,0.,0.]])

    x0 = [float(policy[1][0]),float(policy[1][1]),float(policy[2][0]),0.]
    x0[-1] = float(min(constraints(x0)[:5]))
    result = minimize(lambda x:-x[3],x0,jac=lambda x:np.array([0.,0.,0.,-1.]),
                      constraints=dict(type="ineq",fun=constraints,jac=jac),
                      bounds=[(0.,1.)]*3+[(None,None)],method="SLSQP",
                      options=dict(maxiter=150,ftol=1.e-13))
    a,b,c,t = result.x
    row = simplex((a,b,1-a-b))
    other = simplex((c,0.,1-c))
    check(other[1]==0,"C support")
    return (UNIT[0],row,other),simplex(result.multipliers[:5]),int(result.status),int(result.nit)


@lru_cache(maxsize=4096)
def solve(prior,base,m):
    allowed = feasible(base,m,())
    check(project(prior,allowed)[0]==prior,"prior")
    status,iters = 0,0
    if m==1:
        policy = (UNIT[0],UNIT[2] if base else UNIT[1],UNIT[2])
        scores = guarantees(prior,base,m,policy,extremes(m))
        idx = scores.index(min(scores))
        weights = tuple(F(int(i==idx)) for i in range(5))
        original = min(scores)
        route = "exact"
    else:
        original,d = best(prior,allowed,m)
        policy = tuple(after(prior,base,m,"face",d,v) for v in range(3))
        check(original==min(guarantees(prior,base,m,policy,extremes(m))),"shift control")
        if base:
            _,delta = best(prior,allowed,m,1<<40)
            proposal = tuple(after(prior,base,m,"face",delta,v) for v in range(3))
            r = prior[0]-delta
            a = F(m-1,m)*(1-r)
            lam = a/(r+a)
            weights = (lam,F(0),F(0),1-lam,F(0))
            route = "binary"
        else:
            proposal,weights,status,iters = numerical(prior,base,m,policy)
            route = "slsqp"
        if min(guarantees(prior,base,m,proposal,extremes(m)))>original:
            policy = proposal
    low,high = verify(prior,base,m,policy,weights)
    check(low>=original>=0,"control")
    return dict(policy=policy,weights=weights,lower=low,upper=high,control=original,
                route=route,status=status,iterations=iters)
