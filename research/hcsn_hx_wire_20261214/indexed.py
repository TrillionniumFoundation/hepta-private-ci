"""Equity stopping under indexed payments and correlated moving boundary."""
import json
from math import exp,sqrt
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr,log_ndtr,roots_legendre
from hx_reference import HX
from wedge import pressure,L

R,D,S,T = .08,.04,.30,2.
nodes,weights = roots_legendre(144)


def hit(x,mu,s):
    d = s*sqrt(T)
    a,b = (-x-mu*T)/d,(-x+mu*T)/d
    image = exp(log_ndtr(b)-2*mu*x/s**2)
    return ndtr(a)+image, -2*exp(-a*a/2)/(sqrt(2*np.pi)*d)-2*mu*image/s**2


def test(g,omega,rho):
    s2 = S**2+omega**2-2*S*omega*rho
    s = sqrt(s2)
    mu = R-D-S**2/2-g+omega**2/2
    cov = S*omega*rho-omega**2
    h = HX(r=R-g,delta=D,sigma=s,m=T)
    if abs(h.a*s2-(mu+cov))>1e-13: raise ValueError("tilt")
    if not (h.alpha*h.B/T<=min(h.p,h.cR) and (D+h.alpha/T)*h.B-(1-h.tax)*h.C-h.p<0):
        raise ValueError("payout conditions")
    x = .32
    def surviving(t,tilt):
        sd = s*sqrt(t)
        lower = max(-12.,(-x-mu*t)/sd)
        z = .5*(12+lower)+.5*(12-lower)*nodes
        y = x+mu*t+sd*z
        density = np.exp(-z*z/2)/sqrt(2*np.pi)
        if tilt: density *= np.exp((g-cov*cov/(2*s2))*t+cov/s2*sd*z)
        return float(.5*(12-lower)*(weights@(density*(-np.expm1(-2*x*y/(s2*t))))))
    def first(t):
        k = x*exp(-(x+mu*t)**2/(2*s2*t))/(s*sqrt(2*np.pi*t**3))
        return k*exp((g-cov*cov/(2*s2))*t+cov/s2*(-x-mu*t))
    discount = R+h.liquidity
    principal = h.p*exp(-discount*T)*surviving(T,True)
    coupon = h.C/T*quad(lambda t:exp(-discount*t)*surviving(t,True),0,T,epsabs=1e-12)[0]
    recovery = h.alpha*h.B/T*quad(lambda t:exp(-discount*t)*first(t),0,T,epsabs=1e-12)[0]
    price = float(h.bond(x))
    def residual(z):
        # Numerical partials in (log V, log Y) before the change of measure.
        def val(u,v):
            return exp(v)*float(h.equity(z+u-v))
        h0 = 3e-4
        def derivatives(a,b):
            y = np.array([val(a*k*h0,b*k*h0) for k in (-2,-1,0,1,2)])
            return ((y@np.array([1,-8,0,8,-1]))/(12*h0),
                    (y@np.array([-1,16,-30,16,-1]))/(12*h0*h0))
        u,uu = derivatives(1.,0.)
        v,vv = derivatives(0.,1.)
        uv = .5*(derivatives(1.,1.)[1]-uu-vv)
        generator = ((R-D-S**2/2)*u+(g-omega**2/2)*v+S**2/2*uu+
                     rho*S*omega*uv+omega**2/2*vv)
        payout = D*h.B*exp(z)-(1-h.tax)*h.C+float(h.bond(z))-h.p
        return R*val(0.,0.)-generator-payout
    actual,slope = hit(x,mu,s)
    eps = 1e-5
    grad = (hit(x+eps,mu,s)[0]-hit(x-eps,mu,s)[0])/(2*eps)
    checks = dict(ordinary_bridge=abs(actual-1+surviving(T,False)),
                  tilted_bridge=abs(float(h.hit(x))-1+exp(-g*T)*surviving(T,True)),
                  price=abs(price-coupon-principal-recovery),
                  PDE=max(abs(residual(z)) for z in (.05,.13,.32,.7,1.2,2.)),
                  derivative=abs(slope-grad))
    if checks["PDE"]>3e-6 or max(v for k,v in checks.items() if k!="PDE")>1e-9:
        raise ValueError(checks)
    out = dict(g=g,omega=omega,rho=rho,boundary=h.B,mu=mu,tilted_mu=mu+cov,
               relative_volatility=s,bond=price,original_hit=actual,tilted_hit=float(h.hit(x)),
               independent_union=actual*(2-actual),original_slope=slope,checks=checks)
    if rho==0 and abs(mu)<1e-12:
        corr = omega**2/s2
        union,d = pressure(x*L/(s*sqrt(T)),corr)
        out.update(margin_correlation=corr,common_index_any_hit=float(union),
                   common_index_slope=float(d*L/(s*sqrt(T))))
    return out


if __name__=="__main__":
    result = [test(*c) for c in ((0.,0.,0.),(.015,.2,-.6),(.015,.2,0.),(.015,.2,.6),(.03,.25,.1))]
    print(json.dumps(result,indent=2,allow_nan=False))
