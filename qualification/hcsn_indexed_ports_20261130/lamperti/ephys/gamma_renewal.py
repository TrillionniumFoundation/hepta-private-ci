"""Persistent Gamma precision, exact physical reset count tails, and causal posterior propagation."""
from dataclasses import dataclass
import math
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import gammaln,log_ndtr,logsumexp
from gamma_closed_port import logtails,torch_hit_probability


def reset_tail(n,d0,reset,m,beta,k,T,refractory):
    if n<1 or int(n)!=n or reset<=0 or refractory<0 or T<0:raise ValueError('invalid count, reset, refractory or horizon')
    remaining=T-(n-1)*refractory
    if remaining<=0:return 0.
    return float(np.exp(logtails(d0+(n-1)*reset,m,beta,k,remaining)[1]))


def torch_reset_tail(n,d0,reset,m,beta,k,T,refractory):
    import torch
    if n<1 or int(n)!=n:raise ValueError('count must be a positive integer')
    remaining=T-(n-1)*refractory
    active=remaining>0
    safe=torch.where(active,remaining,torch.ones_like(remaining))
    p=torch_hit_probability(d0+(n-1)*reset,m,beta,k,safe)
    return torch.where(active,p,torch.zeros_like(p))


@dataclass(frozen=True)
class PrecisionPosterior:
    """Density proportional to w^(shape-1) exp(-rate*w) product_i[1-exp(-bridge_i*w)]."""
    shape:float
    rate:float
    bridge:tuple=()

    def __post_init__(self):
        if self.shape<=0 or self.rate<=0 or any(c<=0 for c in self.bridge):raise ValueError('strictly positive parameters required')

    def after_hit(self,d,m,t):
        if d<=0 or t<=0:raise ValueError('positive time and distance required')
        return PrecisionPosterior(self.shape+.5,self.rate+(d+m*t)**2/(2*t),self.bridge)

    def after_alive(self,d,y,m,t):
        if min(d,y,t)<=0:raise ValueError('positive margins and time required')
        return PrecisionPosterior(self.shape+.5,self.rate+(y-d-m*t)**2/(2*t),self.bridge+(2*d*y/t,))

    def rates_signs(self):
        r=np.array([self.rate]);s=np.array([1.])
        for c in self.bridge:r=np.r_[r,r+c];s=np.r_[s,-s]
        return r,s

    def log_positive_integral(self,log_extra=None):
        k=self.shape;b=self.rate;C=np.array(self.bridge,float)/b
        def derivative(z):
            u=C*z
            return k-z+np.sum(u*np.exp(-u)/(-np.expm1(-u)))
        z0=brentq(derivative,k,k+len(C)) if len(C) else k
        def base(log_z):
            z=np.exp(log_z);q=C*z
            return k*log_z-z+np.log(-np.expm1(-q)).sum()
        center=np.log(z0);peak=base(center)
        def f(r):
            y=center+r;v=base(y)-peak
            if log_extra is not None:v+=log_extra(np.exp(y)/b)
            return np.exp(v)
        # Left tail at least gamma-shape exponential in log z; the upper gamma tail is double-exponential.
        val=quad(f,-max(35.,80/k),0,epsabs=1e-13,epsrel=2e-11,limit=220)[0]
        val+=quad(f,0,7,epsabs=1e-13,epsrel=2e-11,limit=220)[0]
        if val<=0:raise FloatingPointError('positive posterior integral below precision')
        return np.log(val)+peak-k*np.log(b)

    def log_normalizer(self):
        if not self.bridge:return gammaln(self.shape)-self.shape*np.log(self.rate)
        if len(self.bridge)<=10:
            r,s=self.rates_signs();lp=-self.shape*np.log(r)
            val,sign=logsumexp(lp,b=s,return_sign=True)
            if sign>0 and logsumexp(lp)-val<10:return gammaln(self.shape)+val
        return self.log_positive_integral()

    def log_hit_density(self,d,m,t):
        new=self.after_hit(d,m,t)
        return np.log(d)-.5*np.log(2*np.pi*t**3)+new.log_normalizer()-self.log_normalizer()

    def log_alive_density(self,d,y,m,t,reference_variance_y=1.):
        if reference_variance_y<=0:raise ValueError('positive endpoint Jacobian variance required')
        new=self.after_alive(d,y,m,t)
        return -.5*np.log(2*np.pi*t*reference_variance_y)+new.log_normalizer()-self.log_normalizer()

    def probability(self,d,m,t):
        if min(d,t)<=0:raise ValueError('positive distance and time required')
        lp=self.log_normalizer()
        if len(self.bridge)<=10:
            r,s=self.rates_signs();_,lf=logtails(d,m,r,self.shape,t)
            terms=-self.shape*np.log(r)+lf
            val,sg=logsumexp(terms,b=s,return_sign=True)
            if sg>0 and logsumexp(terms)-val<10:
                ans=np.exp(gammaln(self.shape)+val-lp)
                if ans<=1+1e-12:return float(min(1.,ans))
        def event(w):
            scale=np.sqrt(w/t)
            return np.logaddexp(log_ndtr(-(d+m*t)*scale),-2*w*d*m+log_ndtr((-d+m*t)*scale))
        return float(np.exp(self.log_positive_integral(event)-lp))
