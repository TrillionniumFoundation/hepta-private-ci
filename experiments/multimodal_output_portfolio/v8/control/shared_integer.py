"""Separate integer enumeration at the equal prior for two exactly specified examples."""
import itertools as it
from fractions import Fraction as F
from functools import lru_cache
import numpy as np
from shared import instance, specialized

SCALE=2000


def units(x):
    a=np.rint(x*SCALE).astype('int64')
    assert abs(a/SCALE-x).max()<1.e-12
    return a


def check(model):
    e,m,l,p,q=model()
    assert np.all(q==.5) and np.all(p[:,1:]==.5)
    # All final-bit and middle-bit changes to late costs are mask-independent.
    offset=l-l[:,:,0:1,0:1,:]
    assert abs(offset-offset[...,:1]).max()<1.e-12
    rate=np.rint(p[:,0]*200).astype('int64')
    assert np.allclose(rate/200,p[:,0]) and rate.sum()==200
    final=units(l.mean(3))
    e,m=units(e),units(m)
    masks=np.array(list(it.product(range(8),repeat=4)))
    cost=np.array([1,65,49,113,193,257,241,305])
    masks=masks[cost[masks].sum(1)<=772]
    @lru_cache(None)
    def minimum(t,w0,w1):
        v=w0*final[0,list(t),0]+w1*final[1,list(t),0]
        return int(v[np.arange(4),masks].sum(1).min())
    best_ad=best_pre=None
    for s in it.combinations(range(8),5):
        ts=list(it.combinations(s,4))
        pre=[0]*5
        ad=0
        for z in it.product((0,1),repeat=5):
            b=dict(zip(s,z))
            w=(100,100) if 0 not in s else tuple(map(int,rate if b[0] else 200-rate))
            initial=sum(w[o]*int(m[o,j,b[j]] if j in s else e[o,j]) for j in range(8) for o in range(2))
            choices=[]
            for i,t in enumerate(ts):
                delta=sum(w[o]*int(final[o,j,b[j],0]-final[o,j,0,0]-m[o,j,b[j]])
                          for o in range(2) for j in t)
                amount=initial+delta+minimum(t,*w)
                pre[i]+=amount
                choices.append(amount)
            ad+=min(choices)
        if best_ad is None or ad<best_ad:
            best_ad=ad
        if best_pre is None or min(pre)<best_pre:
            best_pre=min(pre)
    denom=SCALE*200*32
    return F(best_ad,denom),F(best_pre,denom)


if __name__=='__main__':
    assert check(instance)==(F(35463,2000),F(35463,2000))
    assert check(specialized)==(F(372263,20000),F(189,10))
    print('two rational optimal values and two precommitments verified')
