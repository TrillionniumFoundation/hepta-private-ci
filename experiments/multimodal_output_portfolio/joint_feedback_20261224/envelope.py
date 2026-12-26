"""Outer bound on all constant-risk optimizers, including ties and contingent plans."""
from math import inf
import json

import numpy as np
from switch import ce, reduce, require, policy, sample, table, RISK


def atoms(tree, p):
    n = len(p)
    zero,one,two=tree
    ps=[np.full((n,4),.25)]
    ys=[np.repeat(zero[:,None],4,axis=1)]
    dyn=[zero]
    for i in range(4):
        for j in range(5):
            for k in range(5):
                y, w, cont = [], [], []
                for s,h in enumerate([j,k]):
                    a = p[:,i] if s else 1.-p[:,i]
                    b = p[:,h-1] if h else np.full(n,.5)
                    outcome=two[:,i,s,h-1,:] if h else np.repeat(one[:,i,s,None],2,axis=1)
                    y.extend(outcome.T)
                    w.extend((a*(1.-b),a*b))
                    cont.append(ce(outcome[:,0],outcome[:,1],b,RISK[1+i]))
                ps.append(np.stack(w,-1))
                ys.append(np.stack(y,-1))
                dyn.append(ce(cont[0],cont[1],p[:,i],1.))
    ps,ys,dyn=np.stack(ps,1),np.stack(ys,1),np.stack(dyn,1)
    require(np.max(abs(ps.sum(-1)-1))<5e-16 and (ps>0).all(),'positive weights')
    require(np.max(abs(dyn.max(1)-policy(tree,p)[1]))<5e-15,'plan enumeration')
    return ps,ys,dyn


def constant(ps,ys,eta):
    if eta==0:
        return (ps*ys).sum(-1)
    if eta==inf:
        return ys.min(-1)
    require(0<eta<=128,'range')
    return -np.log(np.einsum('ijk,ijk->ij',ps,np.exp(-eta*ys)))/eta


def bound(ps,ys,dyn,grid,tol=1e-11):
    require(grid[0]==0 and grid[-1]==inf and np.all(np.diff(grid)>0),'cover')
    rows=np.arange(len(ps))
    optimum=dyn.max(1)
    envelope=np.full(len(ps),-np.inf)
    best, best_eta, upper = -np.inf, None, -np.inf
    left=constant(ps,ys,grid[0])
    for l,r in zip(grid,grid[1:]):
        value=reduce(dyn[rows,left.argmax(1)])
        if value>best:
            best,best_eta=value,l
        right=constant(ps,ys,r)
        require((right<=left+tol).all(),'risk monotonicity')
        plausible=left+tol>=right.max(1,keepdims=True)
        cap=np.where(plausible,dyn,-np.inf).max(1)
        require((cap>=dyn[rows,left.argmax(1)]-tol).all(),'excluded winner')
        envelope=np.maximum(envelope,cap)
        upper=max(upper,reduce(cap))
        left=right
    oracle=reduce(optimum)
    require(best<=upper+tol and upper<=oracle+tol,'bounds')
    return dict(intervals=len(grid)-1,tested_finite_best=float(best),best_eta=float(best_eta),
                constant_upper=float(upper),dynamic=float(oracle),
                constant_gap_min=float(oracle-upper),constant_gap_max=float(oracle-best),
                input_dependent_upper=float(reduce(envelope)),
                input_dependent_gap_min=float(oracle-reduce(envelope)),
                contexts_excluded=int((optimum-envelope>tol).sum()),
                tolerance=tol)


def experiment():
    _,q,p,_=sample(4021,8192,False)
    tr=table(q)
    ps,ys,dyn=atoms(tr,p)
    for e in [0., .5, 1., 1.6, 2., 4/3]:
        ref=policy(tr,p,e)[1]
        require(np.max(abs(ref-constant(ps,ys,e).max(1)))<5e-15,'flat vs feedback')
    result={}
    for steps in [8,32,64]:
        grid=[i/steps for i in range(2*steps+1)]+[2.25,2.5,3.,4.,6.,8.,12.,16.,32.,64.,128.,inf]
        result[str(steps)]=bound(ps,ys,dyn,grid)
    return result


if __name__=='__main__':
    print(json.dumps(experiment(),indent=2,allow_nan=False,sort_keys=True))
