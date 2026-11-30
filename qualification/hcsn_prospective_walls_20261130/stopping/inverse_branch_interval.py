"""Prove univalence on both contours used by the direct transition-logit write."""
import json
from pathlib import Path
import sys

from mpmath import iv

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hcsn_hx_obstacle_interval"))
from classify import boundary, bounds, normal, ROOT_TWO_PI


def certify(n=256):
    r,delta,sig,q,tax,alpha,c,p=map(iv.mpf,(".08",".02",".23",".09",".27",".6","6.39","61.68"))
    v=sig**2
    mu=r-delta-v/2
    a=mu/v
    wall=boundary(delta,iv.mpf(1),sig,alpha,q-r,False,r=r,total_p=p,total_c=c,tax=tax)
    R=alpha*wall
    dc=-2*(delta*wall-(1-tax)*c+R-p)/v
    zq=iv.sqrt(mu**2+2*v*q)/v
    def cdf(x):
        return iv.mpf([normal(x.a).a, normal(x.b).b])
    def pdf(x):
        return iv.exp(-x**2/2)/ROOT_TWO_PI
    width=iv.pi/(2*n)
    bins=[]
    for j in range(n):
        th=iv.mpf([(j*width).a,((j+1)*width).b])
        rt,rT=iv.sin(th),iv.cos(th)
        t,T=rt**2,rT**2
        u,x=a*sig*rT,zq*sig*rT
        fx=-2*pdf(u)/sig-2*a*rT*cdf(u)
        gx=-a*rT+zq*rT*(1-2*cdf(x))-2*pdf(x)/sig
        hscaled=rT*R-(iv.exp(-q*T)*(c/q-p)*fx+(R-c/q)*gx)
        bins.append((rt,t,hscaled))
    moments = {}
    for key in ("0","-.014","1.1",".86"):
        lam=iv.mpf(key)
        s=r+lam
        radical=iv.sqrt(mu**2+2*v*s)
        z=radical/v
        zp=1/radical
        N=2/(radical-mu)
        Np=-2*v/(radical*(radical-mu)**2)
        d=dc
        dp=iv.mpf(0)
        for rt,t,B in bins:
            x=z*sig*rt
            prob=cdf(-x)
            A=sig*iv.exp(-mu**2*t/(2*v))/ROOT_TWO_PI-rt*z*v*iv.exp(s*t)*prob
            dA=-rt*v*iv.exp(s*t)*((zp+z*t)*prob-z*zp*sig*rt*pdf(x))
            common=width*iv.exp(-(q+lam)*t)*B*4/v
            d+=common*A
            dp+=common*(dA-t*A)
        if not d>0:
            raise ArithmeticError(bounds(d))
        moments[key]=wall*(N*dp-Np*d)/d**2
    ratios=[]
    for center,left in (("0","-.014"),("1.1",".86")):
        ratio=moments[left]/moments[center]
        if not moments[center]>0 or not ratio<2:
            raise ArithmeticError((center,bounds(ratio)))
        ratios.append(bounds(ratio))
    return dict(panels=n,first_laplace_moments={k:bounds(v) for k,v in moments.items()},
                left_to_center_ratios=ratios,required_upper=2)


if __name__ == "__main__":
    print(json.dumps(certify(),indent=2))
