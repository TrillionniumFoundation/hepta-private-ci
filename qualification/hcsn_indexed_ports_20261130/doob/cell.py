"""Doob-transform cell using equity and a co-barrier perpetual put on the continuation set."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr, log_ndtr
from scipy.stats import norm


def h(x,eta):
    return np.exp(x)+(1+eta)*np.exp(-x)


def scale(x,eta):
    return (2+eta)/h(x,eta)


def scaled_laplace(x,time,a):
    if time<=0:
        return 0.
    size=a*np.sqrt(time)
    return np.exp(-x+log_ndtr((a*a*time-x)/size))+np.exp(x+log_ndtr((-a*a*time-x)/size))


def count(x,reset,dead,eta,time,a,n):
    if not isinstance(n,int) or n<1 or reset<=0 or dead<0 or eta<0 or time<0 or a<=0:
        raise ValueError('invalid firing index, reset, duration, gain, or noise')
    if x<=0 and n==1:
        return 1.,0.
    x=max(x,0.)
    live=time-(n-1)*dead
    distance=x+(n-1)*reset
    if live<=0:
        return 0.,0.
    value=scale(x,eta)*scale(reset,eta)**(n-1)*scaled_laplace(distance,live,a)
    deriv=lambda y:1/(2+eta)-np.exp(-y)/h(y,eta)
    return value,value*(deriv(x)+(n-1)*deriv(reset))


def drift_mixture_cdf(x,time,a,eta):
    def biased(mu):
        sd=a*np.sqrt(time)
        return ndtr((-x-mu*time)/sd)+np.exp(-2*mu*x/a**2+log_ndtr((mu*time-x)/sd))
    return (np.exp(x)*biased(a*a)+(1+eta)*np.exp(-x)*biased(-a*a))/h(x,eta)


def flux(x,t,a,eta):
    if t<=0:
        return 0.
    return scale(x,eta)*np.exp(-a*a*t/2)*x/(a*np.sqrt(2*np.pi*t**3))*np.exp(-x*x/(2*a*a*t))


def survivor_density(x,y,t,a,eta):
    sd=a*np.sqrt(t)
    return np.exp(-.5*a*a*t)*h(y,eta)/h(x,eta)*norm.pdf((y-x)/sd)/sd*(-np.expm1(-2*x*y/(a*a*t)))


def calibration(x,time,a,cdf):
    ell=scaled_laplace(x,time,a)
    lo,hi=scale(x,0)*ell,np.exp(x)*ell
    if cdf<=lo:
        return 0.
    if cdf>=hi:
        return np.inf
    ratio=cdf/ell
    return (ratio*(np.exp(x)+np.exp(-x))-2)/(1-ratio*np.exp(-x))


def main():
    x,reset,dead,a,eta,time=.35,.24,.08,.45,3.,1.
    tails=[]
    for n in range(1,6):
        p,grad=count(x,reset,dead,eta,time,a,n)
        eps=1.e-4
        fd=(count(x,reset,dead,eta+eps,time,a,n)[0]-count(x,reset,dead,eta-eps,time,a,n)[0])/(2*eps)
        assert abs(fd-grad)<1.e-9
        tails.append(dict(n=n,p=p,d_eta=grad,d_eta_difference=abs(fd-grad)))
    marginal=tails[0]['p']
    mixture=drift_mixture_cdf(x,time,a,eta)
    independent=quad(lambda t:flux(x,t,a,eta),0,time,epsabs=1.e-13)[0]
    survivor=quad(lambda y:survivor_density(x,y,time,a,eta),0,9.,epsabs=1.e-13)[0]
    assert max(abs(marginal-mixture),abs(marginal-independent),abs(1-marginal-survivor))<1.e-11
    limit=scale(x,eta)*np.exp(-x)
    assert abs(calibration(x,time,a,marginal)-eta)<1.e-11
    lower=scale(x,0)*scaled_laplace(x,time,a)
    upper=np.exp(x)*scaled_laplace(x,time,a)
    assert lower<marginal<upper
    rng=np.random.default_rng(81306)
    fitting={}
    for samples in [200,2000,20000]:
        estimated=rng.binomial(samples,marginal,20000)/samples
        fits=np.array([calibration(x,time,a,f) for f in estimated])
        finite=fits[np.isfinite(fits)]
        fitting[samples]={'independent_datasets':len(fits),'estimated_at_zero':float(np.mean(fits==0)),
                          'unbounded':float(np.mean(~np.isfinite(fits))),
                          'finite_fit_median':float(np.median(finite)),
                          'finite_95_percent_interval':np.quantile(finite,[.025,.975]).tolist()}
    report=dict(parameters=dict(x=x,reset=reset,dead=dead,a=a,eta=eta,time=time),
                financial=dict(rate=.08,vol=.3,payout=.07,coupon=.16,boundary=1,put_strike=2),
                unstable_margin=.5*np.log1p(eta),probability_ever_fires=limit,cdf_limits_eta_0_infty=[lower,upper],
                tails=tails,independent_single_cdf=dict(mixture=mixture,integrated_flux=independent,
                complement_of_survivors=1-survivor),exact_edit=calibration(x,time,a,marginal),frequency_edit=fitting)
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path);args=parser.parse_args()
    result=main();args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
