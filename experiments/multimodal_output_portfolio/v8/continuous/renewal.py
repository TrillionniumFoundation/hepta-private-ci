"""Two exact-law immediate reset representations for scalar Brownian motion.

All tensor coordinates evolve independently given their initial coefficients.
Scores are for first derivatives of expectations, not samplewise derivatives.
"""
import math
from typing import NamedTuple

import torch


class Interval(NamedTuple):
    voltage: torch.Tensor
    count: torch.Tensor
    log_density: torch.Tensor
    memory: torch.Tensor | None
    first_fraction: torch.Tensor | None


def _broadcast(*values):
    if any(t.device.type!='cpu' or t.dtype!=torch.float64 for t in values):
        raise TypeError('CPU float64 tensors required')
    x,b,mu,sigma,T,r=torch.broadcast_tensors(*values)
    if not x.numel() or not all(t.isfinite().all() for t in values):
        raise ValueError('empty or nonfinite input')
    if ((x>=b)|(r>=b)|(sigma<=0)|(T<=0)).any():
        raise ValueError('requires x<b, reset<b, sigma>0, T>0')
    return x,b,mu,sigma,T,r


def _check(*terms):
    if not all(v.isfinite().all() for v in terms):
        raise FloatingPointError('nonfinite representation')


def _kill(a):
    # log(1-exp(-a)), with stable values and gradients near zero.
    if (a<=0).any():
        raise FloatingPointError('strictly positive image gap required')
    return (-(-a).expm1()).log()


def joint_log_density(x,b,mu,sigma,T,r,n,u):
    """Counting measure times du, for terminal coordinate u=(b-V)/(b-r)."""
    if u.requires_grad or (u<=0).any() or n.dtype!=torch.long or (n<0).any():
        raise ValueError('use positive detached u and nonnegative integer count')
    g=b-r
    h=b-x+n*g
    a=g*u
    z=h-a
    var=sigma.square()*T
    left=(n>0)&(u>1.)
    correction=torch.where(left,2*(h-g)*(a-g)/var,0.)
    gap=torch.where(left,2*g*(h+a-g)/var,2*h*a/var)
    normal=-.5*(math.log(2*math.pi)+var.log()+(z-mu*T).square()/var)
    return g.log()+normal-correction+_kill(gap)


def marginal(x,b,mu,sigma,T,r,*,gaussian,uniform):
    """One Gaussian plus one uniform. No event cap. No timing information."""
    x,b,mu,sigma,T,r=_broadcast(x,b,mu,sigma,T,r)
    with torch.no_grad():
        if any(v.shape!=x.shape or v.dtype!=x.dtype or v.device!=x.device or
               v.requires_grad for v in (gaussian,uniform)):
            raise ValueError('detached per-coordinate Gaussian and uniform required')
        _check(gaussian,uniform)
        if ((uniform<=0)|(uniform>=1)).any():
            raise ValueError('uniform must lie strictly inside (0,1)')
        var=sigma.square()*T
        z=mu*T+sigma*T.sqrt()*gaussian
        c=-2*var*uniform.log()
        root=torch.hypot(z,c.sqrt())
        maximum=torch.where(z>=0,.5*(z+root),.5*c/(root-z))
        q=(maximum-(b-x))/(b-r)
        _check(z,c,root,maximum,q)
        if (q.abs()>=2**51).any():
            raise OverflowError('unsupported count or distance resolution')
        n=torch.where(q>=0,1+q.floor(),0.).long()
        endpoint=x+mu*T+sigma*T.sqrt()*gaussian-n*(b-r)
        u=(b-endpoint)/(b-r)
        _check(u)
    logp=joint_log_density(x,b,mu,sigma,T,r,n,u)
    path=b-(b-r)*u
    V=endpoint+(path-path.detach())
    _check(V,logp)
    return Interval(V,n,logp,None,None)


def _uniform(t,rng):
    v=torch.rand(t.shape,dtype=t.dtype,generator=rng)
    if (v<=0).any():
        raise FloatingPointError('zero uniform in finite RNG')
    return v


def _normal(t,rng):
    return torch.randn(t.shape,dtype=t.dtype,generator=rng)


@torch.no_grad()
def _fraction(d,offset,s,rng):
    """First-hit odds conditioned on bridge endpoint and a hit.

    The inverse-Gaussian small root is d/denominator. Use reciprocal odds
    for the large root. offset=0 gives the Levy limit.
    """
    h=.5*s.square()*_normal(d,rng).square()/d
    c=offset.abs()
    den=c+h+(h*(2*c+h)).sqrt()
    if (den<=0).any():
        raise FloatingPointError('unresolved first-hit odds')
    small=_uniform(d,rng)*(den+c)<=den
    frac=torch.where(small,d/(d+den),d*den/(c.square()+d*den))
    _check(frac)
    if ((frac<=0)|(frac>=1)).any():
        raise FloatingPointError('unresolved remaining duration')
    return frac


def timed(x,b,mu,sigma,T,r,decay,*,generator,max_hits=256):
    """Restart at every first hit and carry the remaining time.

    Memory equals sum_i exp(-decay*(T-tau_i)). Coefficients stay fixed.
    max_hits rejects the whole computation on excess; no censored sample.
    """
    x,b,mu,sigma,T,r=_broadcast(x,b,mu,sigma,T,r)
    if decay.dtype!=x.dtype or decay.device!=x.device or (decay<0).any():
        raise ValueError('nonnegative float64 decay required')
    if type(max_hits)!=int or max_hits<0:
        raise ValueError('max_hits must be a nonnegative integer')
    shape=x.shape
    x,b,mu,sigma,T,r,decay=[t.flatten() for t in (x,b,mu,sigma,T,r,decay.expand_as(x))]
    _check(decay)
    idx=torch.arange(x.numel())
    end=torch.zeros_like(x)
    memory=torch.zeros_like(x)
    score=torch.zeros_like(x)
    first=torch.full_like(x,-1.)
    counts=torch.zeros_like(x,dtype=torch.long)
    origin=x
    left=T
    visits=0
    while len(idx):
        barrier=b[idx]
        d=barrier-origin
        s=sigma[idx]*left.sqrt()
        drift=mu[idx]*left
        with torch.no_grad():
            z=drift+s*_normal(d,generator)
            away=d-z
            hit=_uniform(d,generator).log() < -2*d*away.clamp_min(0)/s.square()
            _check(z,away,s)
        alive=~hit
        if alive.any():
            j=idx[alive]
            with torch.no_grad():
                # Standardized log-distance remains well-scaled as time tends to zero.
                w=(d[alive]/s[alive])*torch.log1p(-z[alive]/d[alive])
            D,S=d[alive],s[alive]
            k=(S/D)*w
            xi=-(D/S)*k.expm1()-drift[alive]/S
            ll=k-.5*(math.log(2*math.pi)+xi.square())+_kill(2*(D/S).square()*k.exp())
            V=origin[alive]-D*k.expm1()
            _check(V,ll)
            if (V>=b[j]).any():
                raise FloatingPointError('terminal state outside open domain')
            end=end.index_copy(0,j,V)
            score=score.index_add(0,j,ll)
        if not hit.any():
            break
        if visits>=max_hits:
            raise OverflowError('event ceiling exceeded, no result returned')
        j=idx[hit]
        D=d[hit]
        h=left[hit]
        u=_fraction(D,away[hit],s[hit],generator)
        if visits==0:
            first[j]=u
        duration=h*u
        # log(h f_{D}(h u)), unconditional first-passage density in u.
        width=sigma[j]*duration.sqrt()
        ll=(D/width).log()-u.log()-.5*(math.log(2*math.pi)
                                    +((D-mu[j]*duration)/width).square())
        _check(ll)
        score=score.index_add(0,j,ll)
        left=h*(1-u)
        memory=memory.index_add(0,j,(-decay[j]*left).exp())
        counts[j]+=1
        origin=r[j]
        idx=j
        visits+=1
    _check(end,score,memory)
    return Interval(*(t.view(shape) for t in (end,counts,score,memory,first)))


def surrogate(cost,log_density,baseline):
    """Per-replica scalar cost and joint log density, pre-draw or independent baseline."""
    if cost.shape!=log_density.shape or cost.shape!=baseline.shape:
        raise ValueError('reduce independent coordinates to joint scores before calling')
    return cost+(cost-baseline).detach()*(log_density-log_density.detach())
