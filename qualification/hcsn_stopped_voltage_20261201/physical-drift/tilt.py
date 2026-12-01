"""Pricing-measure versus firing-drift tilt, checked by direct first-passage integration."""
from math import exp, sqrt, pi, log
import json
from scipy.integrate import quad
from scipy.special import log_ndtr, logsumexp

def mass(x,sigma,mu,horizon,j=0.):
    # Finite-time transform is well-defined here even if the effective exponent j is negative.
    root=sqrt(max(0.,mu*mu+2*sigma*sigma*j)); width=sigma*sqrt(horizon)
    terms=[(-mu-root)*x/sigma**2+log_ndtr((root*horizon-x)/width),
           (-mu+root)*x/sigma**2+log_ndtr((-root*horizon-x)/width)]
    return exp(logsumexp(terms))
def density(t,x,sigma,mu):
    return (x/(sigma*sqrt(2*pi*t**3)))*exp(-(x+mu*t)**2/(2*sigma*sigma*t))
def run():
    sigma=.23; mu_q=.08-.02-.5*sigma*sigma
    checks=[]
    for x in (.10,.30,.60):
        for mu_p in (-.14,-mu_q,0.,.18):
            for h in (.35,1.,2.):
                j=(mu_p*mu_p-mu_q*mu_q)/(2*sigma*sigma)
                tilted=exp(-x*(mu_p-mu_q)/sigma**2)*mass(x,sigma,mu_q,h,j)
                empirical_law=mass(x,sigma,mu_p,h)
                by_int=quad(density,0,h,args=(x,sigma,mu_p),epsabs=1e-13,epsrel=1e-13)[0]
                checks.append(dict(x=x,h=h,physical_drift=mu_p,pricing_drift=mu_q,
                    effective_exponent=j,pricing_hit_probability=mass(x,sigma,mu_q,h),
                    physical_hit_probability=empirical_law,tilted=tilted,numeric=by_int,
                    absolute_error=max(abs(tilted-by_int),abs(empirical_law-by_int))))
    return dict(max_error=max(v['absolute_error'] for v in checks),cases=checks)
if __name__=='__main__':
    print(json.dumps(run(),indent=2,allow_nan=False))
