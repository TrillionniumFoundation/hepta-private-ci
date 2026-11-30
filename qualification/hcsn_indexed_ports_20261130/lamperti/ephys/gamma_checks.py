"""Direct integration over latent precision and over endpoint independently of training formulas."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import gammaln,ndtr,log_ndtr,stdtr
from gamma_precision import tails


def log_gamma_density(w,k,b):
    return k*np.log(b)-gammaln(k)+(k-1)*np.log(w)-b*w


def marginal_hit(d,m,t,k,b):
    p=k+.5;h=(d+m*t)**2/(2*t)
    return np.exp(np.log(d)-.5*np.log(2*np.pi*t**3)+k*np.log(b)+gammaln(p)-gammaln(k)-p*np.log(b+h))


def marginal_end(d,y,m,t,k,b):
    p=k+.5;h=(y-d-m*t)**2/(2*t);R=b+h;c=2*d*y/t
    return np.exp(k*np.log(b)+gammaln(p)-gammaln(k)-.5*np.log(2*np.pi*t)-p*np.log(R))*(-np.expm1(-p*np.log1p(c/R)))


def latent_integral(fun,k,b):
    # w=e^s, positive measure; finite truncation in log precision far below all tested tolerances.
    return quad(lambda s:np.exp(log_gamma_density(np.exp(s),k,b)+s)*fun(np.exp(s)),-95,10,
                epsabs=3e-13,epsrel=2e-11,limit=240)[0]


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    res=[]
    for k,b,d,m,t,y in [(.45,1.3,.7,0,1.,.8),(.85,2.1,.95,-1.1,2.,.01),
                           (1.48,2.3,4.,-.9,3.,2.),(3.,.9,1.6,.4,.7,1.9),(1.3,12.,20.,-.4,1.,14.)]:
        def f(w):
            h=(d+m*t)**2/(2*t)
            return np.sqrt(w)*d*np.exp(-w*h)/np.sqrt(2*np.pi*t**3)
        def e(w):
            h=(y-d-m*t)**2/(2*t)
            return np.sqrt(w)*np.exp(-w*h)*(-np.expm1(-2*w*d*y/t))/np.sqrt(2*np.pi*t)
        def hit(w):
            c=np.sqrt(w/t);A=-(d+m*t)*c;B=(-d+m*t)*c
            return np.exp(np.logaddexp(log_ndtr(A),-2*w*m*d+log_ndtr(B)))
        F=latent_integral(hit,k,b);_,lc,_,_=tails(np.array([d]),np.array([m]),np.array([b]),k,t)
        mass=quad(lambda u:marginal_end(d,u,m,t,k,b),0,np.inf,epsabs=3e-12,epsrel=2e-11,limit=220)[0]
        one=marginal_hit(d,m,t,k,b);two=marginal_end(d,y,m,t,k,b)
        C=float(np.exp(lc[0]))
        slope=np.log(marginal_hit(d,m,1e-7,k,b)/marginal_hit(d,m,1e-8,k,b))/np.log(10)
        vals=dict(k=k,beta=b,d=d,m=m,T=t,hit_density_error=abs(one-latent_integral(f,k,b)),
                  killed_density_error=abs(two-latent_integral(e,k,b)),cdf_error=abs(F-C),
                  total_mass_error=abs(C+mass-1),asymptotic_slope=slope,target=k-1,
                  student_check=abs(2*stdtr(2*k,-d*np.sqrt(k/(b*t)))-C) if m==0 else None)
        assert max(vals[n] for n in ['hit_density_error','killed_density_error','cdf_error','total_mass_error'])<2e-9
        assert abs(slope-(k-1))<2e-5
        res.append(vals)
    a.output.write_text(json.dumps(res,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
