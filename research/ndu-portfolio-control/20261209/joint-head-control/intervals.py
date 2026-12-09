"""Binary64 outward interval arithmetic for the positive elementary quantities in the solver."""
import numpy as np

INF = np.inf
def down(x): return np.nextafter(x,-INF)
def up(x): return np.nextafter(x,INF)


def exp_point(x):
    """Bounds exp(x) for binary64 x in [-64,64]. exp is never called."""
    x=np.asarray(x,dtype=float)
    if np.max(abs(x))>64:
        raise ValueError('rescaling proof requires abs(x)<=64')
    y=np.ldexp(abs(x),-8)
    lo=np.ones_like(y)
    hi=np.ones_like(y)
    for k in range(16,0,-1):
        lo=down(1+down(down(y*lo)/k))
        hi=up(1+up(up(y*hi)/k))
    # The first omitted term is y^17/17!, with all later ratios <=1/72.
    hi=up(hi+2**-70)
    for _ in range(8):
        lo=down(lo*lo)
        hi=up(hi*hi)
    return np.where(x<0,down(1/hi),lo),np.where(x<0,up(1/lo),hi)


def sums(x,axis,high):
    n=x.shape[axis]
    assert n>0 and n<=256 and np.min(x)>=0
    # Nonnegative sums, any sequential or pairwise association, round to nearest.
    z=np.sum(x,axis=axis)
    factor=1+2*n*np.finfo(float).eps if high else 1-2*n*np.finfo(float).eps
    return up(z*factor) if high else down(z*factor)


def target_probs(delta,s,t):
    """For every gain in [s,t], enclose one target coordinate of a softmax."""
    lower,upper=delta
    xlo=down(np.minimum(lower*s,lower*t))
    xhi=up(np.maximum(upper*s,upper*t))
    eslo=exp_point(xlo)[0]
    eshi=exp_point(xhi)[1]
    return np.maximum(0,down(1/sums(eshi,-1,True))),np.minimum(1,up(1/sums(eslo,-1,False)))


def bounded_probabilities(z,target):
    a=z-z[:,:,target,None]
    return down(a),up(a)
