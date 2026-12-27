"""Exact receipts for a shared observable-state policy over one or two activity orders."""
from fractions import Fraction as F
from base64 import b64encode
from math import lcm
import numpy as np
from scipy.optimize import linprog


def need(ok):
    if not ok:
        raise ValueError("invalid information certificate")


def fraction(x):
    return F(float(max(0,x))).limit_denominator(1000000)


def apply(matrix,vector):
    div=lcm(*(x.denominator for x in vector))
    weights=[int(v*div) for v in vector]
    worst=max(1,int(np.max(abs(matrix),initial=0)))*sum(map(abs,weights))
    kind=object if worst>=1<<61 else np.int64
    return matrix@np.asarray(weights,dtype=kind),div


def exact(returns,harms,policy,lambdas,multipliers):
    n=returns.shape[0]
    need(n in (1,2) and len(lambdas)==n and sum(lambdas)==1)
    need(min(lambdas)>=0 and len(multipliers)==len(harms) and all(x>=0 for x in multipliers))
    need(len(policy)==returns.shape[1] and all(0<=x<=1 for x in policy))
    a=np.vstack([returns,harms])
    projected,div=apply(a,policy)
    lower=F(int(min(projected[:n])),div)
    if lower<0 or min(projected[n:],default=0)<0:
        lower=F(0)
        policy=[F(0)]*len(policy)
    slope,div=apply(a.T,lambdas+multipliers)
    upper=F(sum(int(x) for x in slope if x>0),div)
    need(0<=lower<=upper)
    code=b64encode(np.packbits([int(v==1) for v in policy],bitorder="little").tobytes()).decode()
    fractional=[[i,str(v)] for i,v in enumerate(policy) if 0<v<1]
    prices=[[i,str(v)] for i,v in enumerate(multipliers) if v]
    return [str(lower),str(upper),code,fractional,list(map(str,lambdas)),prices]


def solve(matrix,constrained):
    orders,units,dim=matrix.shape
    need(np.issubdtype(matrix.dtype,np.integer) and orders in (1,2) and units>0 and dim>0)
    need(max(abs(int(matrix.min())),abs(int(matrix.max()))) * matrix.size < 1 << 60)
    matrix=matrix.astype(np.int64,copy=False)
    returns=matrix.sum(axis=1,dtype=np.int64)
    harms=matrix.reshape(-1,dim) if constrained else np.empty((0,dim),dtype=np.int64)
    totals=returns.clip(min=0).sum(axis=1)
    j=int(np.argmin(totals))
    greedy=(returns[j]>0).astype(np.int64)
    if np.all(returns@greedy>=totals[j]) and np.all(harms@greedy>=0):
        mix=[F(int(i==j)) for i in range(orders)]
        return exact(returns,harms,list(map(F,greedy.tolist())),mix,[F(0)]*len(harms))
    a=np.vstack([returns,harms])
    constraints=np.column_stack((-a,np.r_[np.ones(orders),np.zeros(len(harms))]))
    optimum=linprog(np.r_[np.zeros(dim),-1],A_ub=constraints,b_ub=np.zeros(len(a)),
                    bounds=[(0,1)]*dim+[(None,None)],method="highs-ds",
                    options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9})
    need(optimum.success)
    policy=[min(F(1),fraction(v)) for v in optimum.x[:-1]]
    dual=[fraction(v) for v in -optimum.ineqlin.marginals]
    denom=sum(dual[:orders])
    need(denom>0)
    dual=[x/denom for x in dual]
    return exact(returns,harms,policy,dual[:orders],dual[orders:])
