"""Serial terminal-clock experiments; interventions are expressed in physical units."""
import numpy as np
from scipy.linalg import eigh
from scipy.signal import fftconvolve
from scipy.special import log_ndtr

S=np.array([.25,1.])
DX=.12
ETA=.12

class Infeasible(ValueError):
    """The observed discounted terminal times do not imply admissible parameters."""

def f(w,s):
    w=np.asarray(w,dtype=float)
    root=np.sqrt(w*w+2*s)
    return np.where(w>=0,w+root,2*s/(root-w))

def exponent(u,w,s):
    return np.sum(u[:,None]*f(w[:,None],np.atleast_1d(s)),axis=0)

def interventions(u,w,sigma,M):
    yield u,w
    for mask in M:
        yield u+DX*mask/sigma,w
    for mask in M:
        yield u,w+ETA*mask/sigma

def population(u,w,sigma,M):
    return np.array([exponent(a,b,S) for a,b in interventions(u,w,sigma,M)])

def decode(H,M):
    """Uses only terminal-clock log transforms by experiment arm, and known perturbations."""
    k=M.shape[1];m=M.shape[0]
    if np.linalg.matrix_rank(M)<k:
        raise Infeasible('rank_deficient_masks')
    if not np.isfinite(H).all():
        raise Infeasible('zero_discounted_event_mass')
    # Source estimate is shared; no independence of differences is assumed.
    wall=np.linalg.lstsq(M,H[1:1+m]-H[0],rcond=None)[0]
    injected=np.linalg.lstsq(M,H[1+m:]-H[0],rcond=None)[0]
    k1,k2=wall.T
    if np.any(k1<=0) or np.any(k2<=k1):
        raise Infeasible('wall_discount_order')
    c=(S[1]/k2-S[0]/k1)/(k2-k1)
    if np.any(c<=0):
        raise Infeasible('nonpositive_wall_scale')
    d=np.sqrt(.5/c)
    sigma=DX/d
    w=d*(c*k1-S[0]/k1)
    u=injected[:,0]/(f(w+ETA/sigma,S[0])-f(w,S[0]))
    if np.any(u<=0):
        raise Infeasible('nonpositive_distance')
    return u,w,sigma

def terminal_times(rng,u,w,n):
    """Sample latent clocks internally and expose one possibly infinite scalar per trial."""
    total=np.zeros(n)
    for x,v in zip(u,w):
        if v==0.:
            elapsed=(x/rng.standard_normal(n))**2
        else:
            elapsed=rng.wald(x/abs(v),x*x,size=n)
            if v>0.:
                elapsed[rng.random(n)>np.exp(-2*x*v)]=np.inf
        total+=elapsed
    return total

def discounted_samples(times,horizon):
    measured=np.exp(-times[:,None]*S)
    measured[times>horizon]=0.
    return measured

def raw_moments(u,w,s0,count):
    z=1/(w*w+2*s0)
    return np.array([np.sum(u*np.sqrt(z)*z**j) for j in range(count)])

def reconstruct(moments,k,s0):
    indices=np.arange(k)[:,None]+np.arange(k)
    H=moments[indices]
    Z=moments[indices+1]
    try:
        z=eigh(Z,H,eigvals_only=True)
    except np.linalg.LinAlgError:
        raise Infeasible('moment_matrix_not_positive') from None
    if np.any(z<=0) or np.any(z>1/(2*s0)+1e-9):
        raise Infeasible('invalid_drift_nodes')
    u=np.linalg.solve(np.vander(z,N=k,increasing=True).T,moments[:k])/np.sqrt(z)
    wabs=np.sqrt(np.maximum(0,1/z-2*s0))
    return wabs[::-1],u[::-1],np.linalg.cond(H)

def single_cdf(t,u,w):
    rt=np.sqrt(t)
    return np.exp(np.minimum(0.,np.logaddexp(log_ndtr((-u-w*t)/rt),-2*u*w+log_ndtr((-u+w*t)/rt))))

def censored_mass_bounds(u,w,horizon,nbins=32768):
    """Round each clock down/up. The sum differs by no more than K bin widths."""
    h=horizon/nbins
    times=h*np.arange(1,nbins+2)
    mass=np.array([1.])
    for x,v in zip(u,w):
        cdf=single_cdf(times,x,v)
        bins=np.diff(np.r_[0.,cdf])
        assert bins.min()>=-1e-14
        mass=fftconvolve(mass,bins)[:nbins+1]
    down=h*np.arange(nbins+1)
    low=np.sum(mass[:nbins+1-len(u),None]*np.exp(-(down[:nbins+1-len(u),None]+len(u)*h)*S),axis=0)
    high=np.sum(mass[:,None]*np.exp(-down[:,None]*S),axis=0)
    assert np.all(low>0) and np.all(high>=low-1e-13)
    return low,high
