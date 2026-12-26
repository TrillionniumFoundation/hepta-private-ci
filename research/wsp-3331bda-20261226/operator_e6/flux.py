"""Directional event counts, first arrivals and endpoint mass for a renewal CTMC."""
import math
import numpy as np
from scipy.linalg import expm


def generator(q):
    q=np.asarray(q,dtype=np.float64)
    if q.ndim!=2 or len(q)<3 or len(q)!=q.shape[1] or not np.isfinite(q).all():
        raise ValueError("nonfinite or nonsquare generator")
    if (np.abs(q.sum(1)).max()>1e-11 or np.diag(q).max()>0
            or (q-np.diag(np.diag(q))).min()<0 or q[-2,-1] or q[-1,-2]):
        raise ValueError("invalid rates or cross-refractory transition")
    return q


def rates(q):
    n=len(q)-2
    r=np.zeros((len(q),4))
    r[:n,:2]=q[:n,n:]
    r[n:,2:]=np.diag(q[n:,:n].sum(axis=1))
    return r


def block(q,t):
    q=generator(q)
    if not 0<=t<=2:
        raise ValueError("duration outside [0,2]")
    n=len(q)
    u=np.zeros((n+4,n+4))
    u[:n,:n]=q
    u[:n,n:]=rates(q)
    result=expm(t*u)
    return result[:n,:n],result[:n,n:]


def poisson(q,t,threshold=1e-16):
    """Independent nonnegative uniformization recurrence, no matrix exponential."""
    q=generator(q)
    if not (0<=t<=2 and np.isfinite(threshold) and 0<threshold<1):
        raise ValueError("invalid duration or truncation target")
    nu=float(-np.min(np.diag(q)))
    mu=nu*t
    if mu>500:
        raise ValueError("split long intervals before uniformization")
    n=len(q)
    step=np.eye(n)
    counts=np.zeros((n,4))
    if mu==0:
        return step,counts,0,0.
    kernel=step+q/nu
    if kernel.min()<-1e-15:
        raise ValueError("negative uniformized transition")
    # Directly sum transition-type probabilities per discrete step.
    hit=kernel[:-2,-2:]
    reset=kernel[-2:,:-2].sum(1)
    w=math.exp(-mu)
    p=w*step
    c=np.zeros_like(counts)
    k=0
    while True:
        if k+2>mu:
            tail=w*mu/(k+1)/(1-mu/(k+2))
            bound=max(tail,mu*(tail+w))
            if bound<=threshold:
                return p,c,k,bound
        counts[:,:2]+=step[:,:-2]@hit
        counts[:,2:]+=step[:,-2:]*reset
        step=step@kernel
        k+=1
        w*=mu/k
        p+=w*step
        c+=w*counts
        if k>4096:
            raise ArithmeticError("Poisson series did not converge")


def first(q,t):
    """Initial rows restricted to the active set. Direction order is minus, plus."""
    q=generator(q)
    if not 0<=t<=2:
        raise ValueError("invalid duration")
    killed=q.copy()
    killed[-2:]=0.
    p=expm(t*killed)
    return p[:-2,-2:],p[:-2,:-2]@q[:-2,-2:],p


def maxabs(x):
    return float(np.max(np.abs(x)))


def check(q,t):
    q=generator(q)
    p,c=block(q,t)
    f,density,absorbed=first(q,t)
    pu,cu,k,b=poisson(q,t)
    killed=q.copy()
    killed[-2:]=0.
    au,fu,k0,b0=poisson(killed,t)
    half,half_c=block(q,t/2)
    exposure=np.eye(len(q))[:,-2:]
    # Endpoint counts start with the initial refractory indicator.
    residuals=dict(
        transition=maxabs(p-pu), events=maxabs(c-cu),
        first_hit=maxabs(f-fu[:-2,:2]), killed=maxabs(absorbed-au),
        first_density=maxabs(density-au[:-2,:-2]@q[:-2,-2:]),
        flux_equation=maxabs(density-(q[:-2,:-2]@f+q[:-2,-2:])),
        balance=maxabs(p[:,-2:]-exposure-c[:,:2]+c[:,2:]),
        semigroup_transition=maxabs(p-half@half),
        semigroup_counts=maxabs(c-half_c-half@half_c),
        first_complement=maxabs(f.sum(1)+absorbed[:-2,:-2].sum(1)-1),
        stochastic=maxabs(p.sum(1)-1))
    if max(residuals.values())>2e-11 or min(p.min(),c.min(),f.min(),density.min(),
            (c[:-2,:2]-f).min(),(f.sum(1)-p[:-2,-2:].sum(1)).min()) < -2e-11:
        raise ArithmeticError("operator identity failed")
    return p,c,f,density,dict(residuals=residuals,poisson_cutoff=max(k,k0),
                                tail_estimate=max(b,b0))
