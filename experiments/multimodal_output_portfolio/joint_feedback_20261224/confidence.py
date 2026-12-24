"""One-dimensional continuation envelope for independent preview-answer pairs."""
from fractions import Fraction as F
from itertools import product
from math import exp,log,prod
import json

import numpy as np
from dominance import exponential
from window_control import BITS,FEE,schedule,require
from test_hits import hits


def witness():
    # Every event has positive mass. Rows are the observable bit and columns the target.
    return [
        [[F(8,11)*F(68,100),F(8,11)*F(32,100)],[F(3,11)*F(2,100),F(3,11)*F(98,100)]],
        [[F(57,200),F(43,200)],[F(43,200),F(57,200)]],
        *[[[F(9,20),F(1,20)],[F(9,20),F(1,20)]] for _ in range(2)]]


def proof():
    tables=witness()
    for m in tables:
        assert sum(sum(r) for r in m)==1 and min(min(r) for r in m)>0
    prior=[max(sum(r[k] for r in m) for k in range(2)) for m in tables]
    post=[sum(max(r) for r in m) for m in tables]
    def bound(c,cost):
        out=[F(0),F(0)]
        for h in product((0,1),repeat=4):
            w=prod(v if b else 1-v for v,b in zip(c,h,strict=True))
            v=exponential(F(cost,256)-F(sum(h),8)-F(min(h),2))
            for j in (0,1):
                out[j]+=w*v[j]
        return out
    values={(0,0,0):bound(prior,33)}
    for i,m in enumerate(tables):
        arms={}
        for j in range(5):
            if j==i+1:
                continue
            for s,r in enumerate(m):
                c=list(prior)
                c[i]=max(r)/sum(r)
                if j:
                    c[j-1]=post[j-1]
                price=40+FEE[i]+(FEE[j-1] if j else 1)
                arms[j,s]=[sum(r)*u for u in bound(c,price)]
        for j,k in product(range(5),repeat=2):
            if i+1 not in (j,k):
                values[i+1,j,k]=[arms[j,0][a]+arms[k,1][a] for a in (0,1)]
    pre={k:v for k,v in values.items() if k[1]==k[2]}
    assert len(values)==65 and len(pre)==17
    best=values[1,0,2]
    static=pre[1,0,0]
    assert best[1]<min(v[0] for k,v in values.items() if k!=(1,0,2))
    assert static[1]<min(v[0] for k,v in pre.items() if k!=(1,0,0))
    assert best[1]*exponential(F(1683,1000000))[1]<static[0]
    assert static[1]<best[0]*exponential(F(1684,1000000))[0]
    return dict(feedback=[1,0,2],preset=[1,0,0],strict_ce_gain=['0.001683','0.001684'],
          observation_plans=len(values),preset_plans=len(pre),prior=list(map(str,prior)),after=list(map(str,post)))


def joint(m):
    q=np.ones((len(m),16,16))
    for j in range(4):
        q*=m[:,j][:,BITS[:,j,None],BITS[None,:,j]]
    return q


def envelope(m):
    b=1-exp(-1/8)
    k=exp(-.5)-exp(-1)
    c=m.sum(2).max(-1)
    mass=m.sum(-1)
    z=m.max(-1)
    high=np.divide(z,mass,out=np.full_like(z,.5),where=mass>0)
    after=z.sum(-1)
    delta=after-c
    values=[hits(c)*exp(1/256)]
    pre=[values[0]]
    gaps=[]
    for i in range(4):
        w=c[:,None,:].repeat(2,axis=1)
        w[:,:,i]=high[:,i]
        a=(1-b*w).prod(-1)
        rho=k*w.prod(-1)/a
        intercept=[np.full(len(m),exp(1/256))]
        slope=list(intercept)
        for j in range(4):
            if i==j:
                continue
            f=exp(FEE[j]/256)
            intercept.append(f*(1-b*delta[:,j]/(1-b*c[:,j])))
            slope.append(f*(1+delta[:,j]/c[:,j]))
        u,v=np.stack(intercept,1),np.stack(slope,1)
        weights=a*mass[:,i]
        soft=(u[:,None,:]-v[:,None,:]*rho[...,None]).min(-1)
        center=(rho*weights).sum(1)/weights.sum(1)
        fixed=(u-v*center[:,None]).min(1)
        charge=exp((8+FEE[i])/256)
        pre.append(fixed*weights.sum(1)*charge)
        values.append((soft*weights).sum(1)*charge)
        # Range of all slopes times weighted centered absolute deviation divided by two.
        upper=.5*(v.max(1)-v.min(1))*(weights*abs(rho-center[:,None])).sum(1)*charge
        gaps.append(upper)
    factor=exp(32/256)
    return tuple(np.stack(x,axis=1)*factor for x in (values,pre,gaps))


def check():
    rng=np.random.default_rng(712)
    m=rng.dirichlet(np.full(4,.34),size=(2048,4)).reshape(-1,4,2,2)
    sym=rng.uniform(.5,1,(512,4))
    equal=np.stack([sym,1-sym,1-sym,sym],-1).reshape(-1,4,2,2)/2
    law=np.concatenate([m,equal,np.asarray(witness(),dtype=float)[None],np.eye(4).reshape(1,4,2,2)])
    f,p,u=envelope(law)
    r=joint(law)
    g=p[:,1:]-f[:,1:]
    require(g.min()>-2e-14 and (g-u).max()<2e-14,'bound')
    symgap=np.max(abs(g[len(m):len(m)+len(equal)]))
    require(symgap<2e-14,'symmetry')
    actual=schedule(r)['value']
    pre=schedule(r,'preset')['value']
    error=max(abs(actual-f.min(1)).max(),abs(pre-p.min(1)).max())
    require(error<2e-14,'envelope')
    return dict(cases=len(law),symmetric=len(equal),max_error=float(error),
        max_symmetric_gap=float(symgap),positive_random=int(((pre-actual)[:len(m)]>1e-13).sum()),
        witness=[-log(actual[-2]),-log(pre[-2])],proof=proof())


if __name__=='__main__':
    print(json.dumps(check(),indent=2,sort_keys=True,allow_nan=False))
