"""Reflect the direct dual-force diffusion at a finite safe margin."""
import json
from pathlib import Path
import sys

import numpy as np
from numpy.polynomial import Polynomial
from scipy.integrate import quad
from scipy.linalg import solve_banded


def h(x,eta):
    return np.exp(x)+(1+eta)*np.exp(-x)


def boundary_slope(upper,eta):
    return np.tanh(upper-.5*np.log1p(eta))


def hitting_laplace(x,upper,eta,a,s):
    beta=boundary_slope(upper,eta)
    k=np.sqrt(1+2*s/a**2)
    solution=lambda z:np.cosh(k*z)-beta*np.sinh(k*z)/k
    return h(0,eta)*solution(upper-x)/(h(x,eta)*solution(upper))


def parts(distance):
    c,ss=np.cosh(distance),np.sinh(distance)
    return Polynomial([c,-ss]),Polynomial([distance*ss,ss-distance*c])


def mean_time(x,upper,eta,a):
    beta=boundary_slope(upper,eta)
    g0,g0k=parts(upper);gx,gxk=parts(upper-x)
    return (g0k(beta)/g0(beta)-gxk(beta)/gx(beta))/a**2


def invert_rate(rate,reset,upper,a,dead):
    g0,g0k=parts(upper);gd,gdk=parts(upper-reset)
    mean=1/rate-dead
    polynomial=g0k*gd-gdk*g0-a*a*mean*g0*gd
    roots=polynomial.roots()
    physical=[r.real for r in roots if abs(r.imag)<1.e-8 and -1+1.e-10<r.real<=np.tanh(upper)+1.e-10]
    if len(physical)!=1:
        return None,roots.tolist()
    beta=physical[0]
    return np.exp(2*upper)*(1-beta)/(1+beta)-1,roots.tolist()


def difference(x,upper,eta,a,s,dx):
    n=round(upper/dx);dx=upper/n
    nodes=np.arange(1,n+1)*dx
    drift=a*a*np.tanh(nodes-.5*np.log1p(eta))
    lower=a*a/(2*dx*dx)-drift/(2*dx)
    higher=a*a/(2*dx*dx)+drift/(2*dx)
    lower[-1]=a*a/(dx*dx)
    ab=np.zeros((3,n));ab[1,:]=a*a/dx**2+s
    ab[0,1:]=-higher[:-1];ab[2,:-1]=-lower[1:]
    rhs=np.zeros(n);rhs[0]=lower[0]
    lap=solve_banded((1,1),ab,rhs)
    ab[1,:]-=s
    mean=solve_banded((1,1),ab,np.ones(n))
    return [np.interp(x,nodes,lap),np.interp(x,nodes,mean)]


def mean_integral(x,upper,eta,a):
    return 2/a**2*quad(lambda u:quad(lambda y:h(y,eta)**2,u,upper)[0]/h(u,eta)**2,0,x)[0]


def main():
    x,d,a,eta,dead=.35,.24,.45,3.,.08
    out=[]
    for upper in [.9,1.2,1.8]:
        laps=[]
        for s in [0.,.25,1.,3.]:
            target=hitting_laplace(x,upper,eta,a,s)
            checks=[difference(x,upper,eta,a,s,delta)[0] for delta in [.005,.0025,.00125]]
            assert abs(checks[-1]-target)<4.e-6
            laps.append(dict(s=s,analytic=target,finite_difference=checks))
        meanx=mean_time(x,upper,eta,a);meand=mean_time(d,upper,eta,a)
        assert abs(mean_time(x,upper,eta,a)-mean_integral(x,upper,eta,a))<1.e-10
        means=[difference(d,upper,eta,a,0.,delta)[1] for delta in [.005,.0025,.00125]]
        assert abs(meand-means[-1])<4.e-5
        rate=1/(dead+meand)
        inferred,roots=invert_rate(rate,d,upper,a,dead)
        assert abs(inferred-eta)<1.e-10
        out.append(dict(upper=upper,laplace=laps,mean_first=meanx,mean_after_reset=meand,
                        mean_fd=means,stationary_rate=rate,direct_eta=inferred,beta_roots=roots,
                        rate_at_eta_zero=1/(dead+mean_time(d,upper,0.,a)),
                        rate_at_eta_very_large=1/(dead+mean_time(d,upper,1.e8,a))))
    return dict(x=x,reset=d,physical_noise=a,eta=eta,refractory=dead,rows=out)


if __name__=='__main__':
    result=main();Path(sys.argv[1]).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
