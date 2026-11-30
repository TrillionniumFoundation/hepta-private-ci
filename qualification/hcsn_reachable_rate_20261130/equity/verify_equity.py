"""Cross-check the existing #7284 stock operator with hitting-density quadrature
and a collocation solve of the stationary equity ODE. No original model code is
required except for the independent quotes being compared.

Usage: python verify_equity.py /path/to/hepta_spiking/pricing.py
"""
import argparse
import importlib.util
import json
from math import exp, hypot, log, pi, sqrt
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import quad, solve_bvp
from scipy.optimize import brentq
from scipy.special import log_ndtr


def load_module(path):
    spec = importlib.util.spec_from_file_location("source_prices",path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def hit_integral(x,mu,sigma,T,q):
    if x==0: return 1.
    a=x/sigma
    m=mu*x/sigma**2
    def integrand(s):
        return sqrt(2/pi)*exp(-.5*(s+m/s)**2-q*(a/s)**2)
    return quad(integrand,a/sqrt(T),np.inf,epsabs=2e-13)[0]


def check(source,premium):
    # Table I constants, Appendix A's normalized equity ODE.
    r,delta,sigma,tax,recovery,m,C,P=.08,.02,.23,.27,.60,1.,6.39,61.68
    q=r+premium
    mu=r-delta-.5*sigma**2
    speed=hypot(mu,sqrt(2*r)*sigma)
    eta=(speed-mu)/sigma**2
    gamma=(speed+mu)/sigma**2
    c_q=C/(m*q)
    forward=exp(-q*m)*(P/m-c_q)
    g0=c_q+forward-P/m-(1-tax)*C
    def moment(discount):
        return quad(lambda x: exp(-eta*x)*hit_integral(x,mu,sigma,m,discount),
                    0.,np.inf,epsabs=1e-12)[0]
    mf,mg=moment(0.),moment(q)
    B=(-g0/eta+forward*mf+c_q*mg)/(delta/(eta-1)+recovery*mg/m)

    def hit(x,q):
        z=hypot(mu,sigma*sqrt(2*q))
        a=(z-mu)/sigma**2
        b=(-z-mu)/sigma**2
        w=sigma*sqrt(m)
        return np.exp(a*x+log_ndtr((-x-z*m)/w))+np.exp(b*x+log_ndtr((-x+z*m)/w))

    def g(x):
        return delta*B*np.exp(x)+g0-forward*hit(x,0)+(recovery*B/m-c_q)*hit(x,q)

    X=5.
    def ode(x,y):
        return np.vstack((y[1],(r*y[0]-mu*y[1]-g(x))/(.5*sigma**2)))
    def constraints(left,right):
        return np.array((left[0], right[1]+gamma*right[0]-(1+gamma)*B*exp(X)-gamma*g0/r))
    mesh=np.linspace(0,X,301)
    solution=solve_bvp(ode,constraints,mesh,np.zeros((2,len(mesh))),tol=2e-9,max_nodes=10000)
    if not solution.success:
        raise RuntimeError(solution.message)
    compare=source.Prices(source.Contract(premium=premium))
    grid=np.linspace(.002,1.2,81)
    emax=max(abs(solution.sol(x)[0]-compare.equity(x)) for x in grid)
    hmax=max(abs(hit_integral(x,mu,sigma,m,s)-compare.hit(x,s)) for s in (0.,q) for x in grid)
    x=log(100/B)
    bond=c_q+forward*(1-hit_integral(x,mu,sigma,m,0))+(recovery*B/m-c_q)*hit_integral(x,mu,sigma,m,q)
    yield_rate=brentq(lambda y:C*(-np.expm1(-y*m))/y+P*exp(-y*m)-bond,.001,.8)
    assert abs(B-compare.boundary)<3e-10 and emax<3e-7 and hmax<3e-11 and abs(solution.sol(0)[1])<1e-7
    return dict(liquidity_premium=premium,boundary=B,boundary_source_abs_difference=abs(B-compare.boundary),
                equity_at_100=solution.sol(x)[0],hit_at_100=hit_integral(x,mu,sigma,m,0),bond_at_100=bond,
                yield_spread_bp=(yield_rate-r)*1.e4,equity_max_abs_difference_81_points=emax,
                hit_max_abs_difference_162_points=hmax,numerical_log_margin_slope_at_contact=solution.sol(0)[1])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    module=load_module(parser.parse_args().source)
    print(json.dumps([check(module,p) for p in (0.,.01,.02)],indent=2))
