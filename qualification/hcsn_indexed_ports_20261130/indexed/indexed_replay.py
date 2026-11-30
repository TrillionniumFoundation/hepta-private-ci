"""Analytic, independent cash-flow, conditional bridge, and history checks for a moving optimal boundary."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import ndtr, log_ndtr
from scipy.stats import norm, qmc


def load_pricing(path):
    spec = importlib.util.spec_from_file_location("hx_pricing", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def hit(x, drift, vol, t=1.):
    sd = vol*math.sqrt(t)
    p, q = (-x-drift*t)/sd, (-x+drift*t)/sd
    reflected = math.exp(-2*drift*x/vol**2)
    f = ndtr(p) + reflected*ndtr(q)
    fx = -(norm.pdf(p)+reflected*norm.pdf(q))/sd - 2*drift/vol**2*reflected*ndtr(q)
    return float(f), float(fx)


class Dynamics:
    def __init__(self, correlation, index_vol=.20):
        self.correlation, self.nu = correlation, index_vol
        self.sigma, self.g, self.r, self.delta = .23, .015, .08, .02
        self.common = self.sigma*correlation-self.nu
        self.idio = self.sigma*math.sqrt(1-correlation**2)
        self.vol = math.hypot(self.common,self.idio)
        self.drift = self.r-self.delta-self.g+(self.nu**2-self.sigma**2)/2
        self.tilt = self.r-self.g-self.delta-self.vol**2/2

    def endpoint(self, x, h, z):
        return x+self.drift*h+self.common*math.sqrt(h)*z

    def conditional(self, x, h, z):
        if x<=0:
            return 1., 0.
        m = self.endpoint(x,h,z)
        sd = self.idio*math.sqrt(h)
        k = 2*x/(self.vol**2*h)
        reflected = math.exp(-k*m+.5*(k*sd)**2+float(log_ndtr((m-k*sd**2)/sd)))
        return ndtr(-m/sd)+reflected, -k*reflected*self.common/self.nu

    def kernel(self, x, y, h, z):
        sd = self.idio*math.sqrt(h)
        return norm.pdf((y-self.endpoint(x,h,z))/sd)/sd*(-math.expm1(-2*x*y/(self.vol**2*h)))

    def two(self, x, h, z1, z2):
        return 1-quad(lambda y:self.kernel(x,y,h,z1)*(1-self.conditional(y,h,z2)[0]),
                      0.,np.inf,epsabs=1e-11)[0]

    def random_check(self, x, seed):
        za, zi = norm.ppf(qmc.Sobol(2,scramble=True,seed=seed).random_base2(14)).T
        zs = self.correlation*za+math.sqrt(1-self.correlation**2)*zi
        y = x+self.drift+self.sigma*za-self.nu*zs
        bridge = np.exp(-2*x*np.maximum(y,0)/self.vol**2)
        grad = np.where(y>0,2*(x+y)*bridge/self.vol**2,0.)
        tilt = np.exp(self.nu*zs-self.nu**2/2)
        return [bridge.mean(),(tilt*bridge).mean(),grad.mean(),(tilt*grad).mean()]


def bond_reference(d, price, x):
    coefficient = (d.correlation*d.sigma*d.nu-d.nu**2)/d.vol
    q = d.r+price.p.premium
    def weighted_hit(t):
        if t==0:
            return 0.
        density = x*math.exp(-(x+d.drift*t)**2/(2*d.vol**2*t))/(d.vol*math.sqrt(2*math.pi*t**3))
        cond_index = math.exp((d.g-coefficient**2/2)*t-coefficient*(x+d.drift*t)/d.vol)
        return density*cond_index
    def prepaid(t):
        stopped = quad(lambda u: weighted_hit(u)*math.exp(d.g*(t-u)),0.,t,epsabs=1e-12)[0]
        return math.exp(-q*t)*(math.exp(d.g*t)-stopped)
    m = price.p.maturity
    return (price.c*quad(prepaid,0.,m,epsabs=1e-12)[0] + price.par*prepaid(m)
            + (price.p.recovery*price.boundary/m)*quad(lambda t: math.exp(-q*t)*weighted_hit(t),
                                                        0.,m,epsabs=1e-12)[0])


def generator(value,v,s,d):
    hv,hs=v*2e-4,s*2e-4
    center=value(v,s)
    pv,mv=value(v+hv,s),value(v-hv,s)
    ps,ms=value(v,s+hs),value(v,s-hs)
    cross=(value(v+hv,s+hs)-value(v+hv,s-hs)-value(v-hv,s+hs)+value(v-hv,s-hs))/(4*hv*hs)
    return ((d.r-d.delta)*v*(pv-mv)/(2*hv)+d.g*s*(ps-ms)/(2*hs)
            +.5*d.sigma**2*v*v*(pv-2*center+mv)/hv**2+.5*d.nu**2*s*s*(ps-2*center+ms)/hs**2
            +d.correlation*d.sigma*d.nu*v*s*cross-d.r*center)


def cases(source):
    out=[]
    for rho in [-.5,.25,.8]:
        d=Dynamics(rho)
        price=source.Prices(source.Contract(r=d.r-d.g,sigma=d.vol,payout=d.delta))
        b,gamma=price.boundary,price.gamma
        p,px=hit(.25,d.drift,d.vol)
        w,wx=hit(.25,d.tilt,d.vol)
        groups=np.asarray([d.random_check(.25,20500+i) for i in range(16)])
        def equity(v,s):
            return s*price.equity(math.log(v/(s*b)))
        def put(v,s):
            return s*b*(v/(s*b))**(-gamma)/gamma
        eq,pt,db=[],[],[]
        for x in [.06,.26,.65]:
            db.append(abs(bond_reference(d,price,x)-price.bond(x)))
            for s in [.7,1.,1.4]:
                v=s*b*math.exp(x)
                cash=d.delta*v+s*(price.bond(x)-(1-price.p.tax)*price.p.coupon-price.par)
                eq.append(abs(generator(equity,v,s,d)+cash)/s)
                pt.append(abs(generator(put,v,s,d))/s)
        recovery=price.p.recovery*b/price.p.maturity
        qstop=d.delta*b+recovery-(1-price.p.tax)*price.p.coupon-price.par
        assert price.par>=recovery and price.c>=price.q*recovery and qstop<=0
        assert max(db)<1e-8 and max(eq)<2e-4 and max(pt)<2e-4
        assert max(abs(groups.mean(axis=0)-[p,w,-px,-wx]))<.003
        grad_fd=max(abs((hit(.25+1e-5,m,d.vol)[0]-hit(.25-1e-5,m,d.vol)[0])/(2e-5)-fx)
                    for m,fx in [(d.drift,px),(d.tilt,wx)])
        out.append(dict(rho=rho,b=b,q_at_stop=qstop,ordinary=p,tilted=w,gradient=[-px,-wx],
                        maximum_gradient_fd_error=grad_fd,bridge_mean=groups.mean(0).tolist(),
                        bridge_scramble_se=(groups.std(0,ddof=1)/4).tolist(),bond_error=max(db),
                        equity_pde_residual=max(eq),put_pde_residual=max(pt)))
    return out


def collision(source):
    rows=[]
    for nu in [.08,.20,.32]:
        a,sigma=.25,.23
        rho=(sigma**2+nu**2-a**2)/(2*sigma*nu)
        d=Dynamics(rho,nu)
        price=source.Prices(source.Contract(r=d.r-d.g,sigma=a,payout=d.delta))
        p=hit(.25,d.drift,a)[0]
        empirical=np.mean([d.random_check(.25,28000+i)[0] for i in range(16)])
        def inverse(observed):
            m=brentq(lambda m:hit(.25,m,a)[0]-observed,-.9,.9,xtol=1e-14)
            recovered=math.sqrt(sigma**2+2*(m-d.r+d.delta+d.g))
            return [recovered,(sigma**2+recovered**2-a**2)/(2*sigma*recovered)]
        rows.append(dict(nu=nu,rho=rho,b=price.boundary,equity=price.equity(.25),
                         put=price.boundary*math.exp(-price.gamma*.25)/price.gamma,
                         ordinary=p,tilted=hit(.25,d.tilt,a)[0],bridge=empirical,
                         recovered_exact=inverse(p),recovered_bridge=inverse(empirical)))
    return rows


def monitored():
    d=Dynamics(.25)
    x,h=.25,.5
    rows=[]
    for z1,z2 in [(1.5,-1.5),(-1.5,1.5),(0.,0.)]:
        expected=d.two(x,h,z1,z2)
        estimates=[]
        for i in range(16):
            z=norm.ppf(qmc.Sobol(2,scramble=True,seed=1200+i).random_base2(13))
            y=d.endpoint(x,h,z1)+d.idio*math.sqrt(h)*z[:,0]
            f=d.endpoint(y,h,z2)+d.idio*math.sqrt(h)*z[:,1]
            live=(y>0)&(f>0)
            c=-2/(d.vol**2*h)
            mass=np.zeros_like(y)
            mass[live]=np.expm1(c*x*y[live])*np.expm1(c*y[live]*f[live])
            estimates.append(1-mass.mean())
        rows.append(dict(z1=z1,z2=z2,exact=expected,bridge=np.mean(estimates),
                         bridge_se=np.std(estimates,ddof=1)/4))
    nodes,weights=np.polynomial.hermite.hermgauss(48)
    checks=[]
    for z in [-1.5,0.,1.5]:
        exact,dx=d.conditional(x,1.,z)
        marginal=sum(w*d.two(x,h,z/math.sqrt(2)+n,z/math.sqrt(2)-n)
                     for n,w in zip(nodes,weights))/math.sqrt(math.pi)
        dz=1e-5/d.nu
        diff=(d.conditional(x,1.,z+dz)[0]-d.conditional(x,1.,z-dz)[0])/(2e-5)
        mass=quad(lambda y: d.kernel(x,y,1.,z),0.,np.inf,epsabs=1e-12)[0]
        checks.append(dict(z=z,exact=exact,semigroup_error=abs(exact-marginal),
                           balance=abs(1-mass-exact),gradient=dx,fd_error=abs(dx-diff)))
    assert max(c['semigroup_error'] for c in checks)<1e-9
    return dict(ordered=rows,checks=checks,half_separation=abs(rows[0]['exact']-rows[1]['exact'])/2)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("pricing",type=Path)
    source=load_pricing(parser.parse_args().pricing)
    print(json.dumps(dict(cases=cases(source),collisions=collision(source),monitored=monitored()),
                     indent=2,allow_nan=False))
