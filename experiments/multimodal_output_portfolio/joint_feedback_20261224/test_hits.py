"""Reference and derivative checks for the hit-based output portfolio."""
import itertools
import math
import numpy as np


def ce(z):
    return -math.log(np.mean(z))


def hits(p):
    p=np.asarray(p,dtype=np.float64)
    return np.prod(1+math.expm1(-1/8)*p,-1)+(math.exp(-1)-math.exp(-.5))*p.prod(-1)


def exact(p):
    states=np.array(list(itertools.product((0.,1.),repeat=4)))
    tails=np.prod(np.where(states,p[...,None,:],1-p[...,None,:]),-1)
    quality=states.sum(1)/8+states.min(1)/2
    return (tails*np.exp(-quality)).sum(-1)


def test():
    rng=np.random.default_rng(11)
    p=np.array(list(itertools.product([0.,.5,1.],repeat=4))+rng.random((128,4)).tolist())
    err=np.max(abs(hits(p)-exact(p)))
    assert err<1e-15
    # A per-output independent mixture over three already normalized policies.
    # Expected exponential loss at mixed weights equals the mixture of vertex losses.
    q=rng.random((128,8,4,3))
    a=rng.dirichlet([2,3,4],(128,4))
    z=hits(np.einsum('nsmk,nmk->nsm',q,a)).mean(1)
    values=[]
    mixed=0.
    for j in itertools.product(range(3),repeat=4):
        v=hits(q[:,:,np.arange(4),list(j)]).mean(1)
        values.append(v)
        mixed+=v*np.prod(a[:,np.arange(4),list(j)],-1)
    gap=np.max(abs(z-mixed))
    assert gap<2e-15 and (z>=np.min(values,axis=0)-2e-15).all()
    out=dict(hits_cases=len(p),worst=float(err),mixtures=len(z),corners=len(values),
             error=float(gap),uniform=ce(hits(np.full((1,4),1/8))))
    print(out)


if __name__=='__main__':
    test()
