"""Nonstationary renewal with a continuously moving affine boundary.

The first-passage kernels and gradient equations are exact. The Volterra
integrals are evaluated with a declared composite trapezoid grid. Independent
Monte Carlo samples exact inverse-Gaussian hitting times without a time grid.
"""
from dataclasses import dataclass, replace, asdict
from pathlib import Path
import json
import argparse
import numpy as np
from scipy.special import ndtr, log_ndtr
from scipy.integrate import trapezoid


@dataclass(frozen=True)
class Parameters:
    drift: float=-.7
    sigma: float=.45
    boundary0: float=0.
    velocity: float=.06
    initial: float=.5
    reset: float=.8
    delay: float=.2
    horizon: float=3.


def density(t,x,nu,sigma):
    t,x=np.broadcast_arrays(np.asarray(t,float),np.asarray(x,float))
    good=(t>0)&(x>0)
    f=np.zeros_like(t);fx=f.copy();fn=f.copy()
    tt=t[good];xx=x[good]
    f[good]=xx/(sigma*np.sqrt(2*np.pi*tt**3))*np.exp(-(xx+nu*tt)**2/(2*sigma*sigma*tt))
    fx[good]=f[good]*(1/xx-(xx+nu*tt)/(sigma*sigma*tt))
    fn[good]=-f[good]*(xx+nu*tt)/(sigma*sigma)
    return f,fx,fn


def cdf(t,x,nu,sigma):
    t,x=np.broadcast_arrays(np.asarray(t,float),np.asarray(x,float))
    f=np.zeros_like(t); good=(t>0)&(x>0)
    tt=t[good];xx=x[good];s=sigma*np.sqrt(tt)
    f[good]=ndtr((-xx-nu*tt)/s)+np.exp(-2*nu*xx/(sigma*sigma)+log_ndtr((-xx+nu*tt)/s))
    return f


def solve(p,step):
    if not np.all(np.isfinite(np.asarray(list(asdict(p).values()),float))) or not np.isfinite(step) or step<=0:
        raise ValueError('Finite model parameters and positive finite quadrature step required.')
    if not (p.sigma>0 and p.delay>0 and p.horizon>0 and p.initial>p.boundary0 and p.reset>p.boundary0+max(0,p.velocity*p.horizon)):
        raise ValueError('Need positive noise/delay and strictly positive initial/reset gaps.')
    n=int(round(p.horizon/step)); lag=int(round(p.delay/step))
    if abs(n*step-p.horizon)>1e-11 or abs(lag*step-p.delay)>1e-11:
        raise ValueError('Reference requires horizon and delay aligned to the declared grid.')
    if n<1 or lag<1 or n>50000:
        raise ValueError('Reference requires positive represented grid/delay and at most 50000 steps.')
    t=np.arange(n+1)*step; nu=p.drift-p.velocity
    first,_,first_nu=density(t,p.initial-p.boundary0,nu,p.sigma)
    flux=first.copy(); grad=-first_nu.copy()
    for i in range(n+1):
        stop=i-lag
        if stop<1:continue
        source=t[:stop+1]; release=source+p.delay
        gap=p.reset-p.boundary0-p.velocity*release
        k,kx,kn=density(t[i]-release,gap,nu,p.sigma)
        kc=-kn-release*kx
        flux[i]+=trapezoid(k*flux[:stop+1],source)
        grad[i]+=trapezoid(kc*flux[:stop+1]+k*grad[:stop+1],source)
    count=float(trapezoid(flux,t)); count_grad=float(trapezoid(grad,t))
    # Reverse-mode derivative of this same declared quadrature; it does not
    # store or reuse the forward sensitivity recurrence.
    adjoint=np.full(n+1,step); adjoint[[0,-1]]*=.5
    kernel_gradient=0.
    for i in range(n,-1,-1):
        stop=i-lag
        if stop<1:continue
        source=t[:stop+1]; release=source+p.delay
        gap=p.reset-p.boundary0-p.velocity*release
        k,kx,kn=density(t[i]-release,gap,nu,p.sigma)
        kc=-kn-release*kx
        kernel_gradient+=adjoint[i]*trapezoid(kc*flux[:stop+1],source)
        weights=np.full(stop+1,step); weights[[0,-1]]*=.5
        adjoint[:stop+1]+=adjoint[i]*weights*k
    adjoint_gradient=float(kernel_gradient+adjoint@(-first_nu))
    first_cdf=float(cdf(p.horizon,p.initial-p.boundary0,nu,p.sigma))
    if n>=lag:
        source=t[:n-lag+1]; release=source+p.delay
        gap=p.reset-p.boundary0-p.velocity*release
        F=cdf(p.horizon-release,gap,nu,p.sigma)
        count_from_cdf=float(first_cdf+trapezoid(flux[:n-lag+1]*F,source))
        active=float(1-first_cdf+trapezoid(flux[:n-lag+1]*(1-F),source))
    else:
        count_from_cdf=first_cdf;active=1-first_cdf
    refractory=float(trapezoid(flux[max(0,n-lag):],t[max(0,n-lag):]))
    return {'step':step,'count':count,'count_gradient_velocity':count_grad,'adjoint_count_gradient_velocity':adjoint_gradient,'jvp_vjp_error':abs(count_grad-adjoint_gradient),'count_from_cdf':count_from_cdf,'count_identity_error':abs(count-count_from_cdf),'active_mass':active,'refractory_mass':refractory,'mass_error':abs(active+refractory-1)}


def stationary_count(p):
    answer=0.;k=0
    while p.horizon-k*p.delay>0:
        answer+=float(cdf(p.horizon-k*p.delay,p.initial-p.boundary0+k*(p.reset-p.boundary0),p.drift,p.sigma));k+=1
    return answer


def exact_mc(p,n=400000,seed=20261208):
    nu=p.drift-p.velocity
    if nu>=0:raise ValueError('This exact inverse-Gaussian sampler uses negative relative drift.')
    rng=np.random.default_rng(seed); time=np.zeros(n); gap=np.full(n,p.initial-p.boundary0); counts=np.zeros(n,dtype=np.int32)
    alive=np.arange(n)
    while len(alive):
        wait=rng.wald(gap[alive]/(-nu),gap[alive]**2/(p.sigma*p.sigma))
        hit=time[alive]+wait; hits=hit<=p.horizon
        fired=alive[hits]; counts[fired]+=1
        time[fired]=hit[hits]+p.delay
        alive=fired[time[fired]<p.horizon]
        gap[alive]=p.reset-p.boundary0-p.velocity*time[alive]
    return {'samples':n,'seed':seed,'mean_count':float(counts.mean()),'standard_error':float(counts.std(ddof=1)/np.sqrt(n))}


def run(output_path=None):
    p=Parameters(); grid=[solve(p,s) for s in [.02,.01,.005]]
    eps=2e-5
    fd=(solve(replace(p,velocity=p.velocity+eps),.005)['count']-solve(replace(p,velocity=p.velocity-eps),.005)['count'])/(2*eps)
    stationary=replace(p,velocity=0.)
    stationary_result=solve(stationary,.005); exact=stationary_count(stationary)
    mc=exact_mc(p)
    report={'parameters':asdict(p),'grid_refinement':grid,'gradient_fd':fd,'gradient_abs_error':abs(fd-grid[-1]['count_gradient_velocity']),'stationary_exact_count':exact,'stationary_numerical':stationary_result,'stationary_abs_error':abs(exact-stationary_result['count']),'exact_inverse_gaussian_monte_carlo':mc,'monte_carlo_z_score':(mc['mean_count']-grid[-1]['count'])/mc['standard_error'],'scope':'Exact nonstationary affine-boundary renewal law, numerical Volterra quadrature; reset is fixed in absolute coordinates and boundary moves continuously within each cycle.'}
    output=Path(output_path) if output_path is not None else Path(__file__).with_name('affine_boundary_renewal_validation.json')
    output.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    run(parser.parse_args().output)
