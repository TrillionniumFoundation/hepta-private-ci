"""Random nonsymmetric trees with disappearing groups, signed changes and a hidden static mixture."""
from types import SimpleNamespace

import numpy as np
import torch

from mixture import Mix,BASE,Law,utility,price,require
from tree_risk import Tree


class Book:
    def __init__(self,y,e):
        self.on=[y]
        self.e=e

    def rewards(self,a):
        return a,self.e[None],None,None


def sample(rng):
    g=np.repeat(np.arange(5),[3,11,13,21,25])
    n=len(g)
    # Irregular signal support and terminal histories with few participants.
    info=rng.integers(0,2,size=(n,4))
    info[:14,1]=0
    info[:3,0]=1
    t=Tree(info[:,:,None],info,"cpu")
    law=Law(t)
    old=rng.uniform(-4.5,1.,size=(n,4))
    new=np.minimum(old+rng.normal(0,.8,size=old.shape),1.)
    a=rng.random((n,4,4))
    b=rng.random((n,4,4))
    p=SimpleNamespace(l=law,book=Book(old,a),i=0,n=1,map=np.zeros((n,1),int))
    mix=Mix(p,g)
    fixed,candidate,h=mix.certify(new,b)
    oldstop=[np.zeros(nn,bool) for nn in t.width[:3]]
    err=0.
    rows=0
    for prob in np.vstack((np.eye(5),rng.dirichlet(np.full(5,.12),size=10),rng.dirichlet(np.ones(5),size=10))):
        w=prob[g]/np.bincount(g)[g]
        def difference(v):
            return utility(price(law,v,oldstop,w),BASE)
        surplus=difference(new)-difference(old)-candidate@prob
        a1=w@(utility(new,BASE)-utility(old,BASE)).mean(1)
        a2=w@(a-b).mean(1)/8.
        err=max(err,float(-surplus),abs(fixed@prob-a1),float(np.max(abs(prob@h-a2))))
        rows+=1
    # Independent check that active slope products majorize every other directional evaluation.
    for j in range(16):
        x,z=rng.normal(size=(2,n,4))
        fx,face=mix.cone(x,mix.anchor)
        fz,_=mix.cone(z,mix.anchor)
        both,_=mix.cone(x+z,mix.anchor)
        err=max(err,float((fx+fz-both).max()),
                float((fz-mix.average((face*z).sum(1))).max()),
                float(abs(fx-mix.average((face*x).sum(1))).max()))
    require(err<1.e-11,"conditional difference")
    return rows,err


if __name__=="__main__":
    torch.set_num_threads(1)
    rng=np.random.default_rng(129701)
    checks=[sample(rng) for _ in range(48)]
    print(sum(a for a,b in checks),"mixtures",48*16,"cone tests",max(b for a,b in checks))
