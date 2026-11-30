"""Independent original-measure bond quadrature and two-state equity PDE residual."""
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

from scipy.integrate import quad


def get_reference(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != "fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35":
        raise ValueError("unexpected #7284 pricing source")
    spec=importlib.util.spec_from_file_location("hcsn_static_prices",path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def evaluate(module,g,nu,rho):
    p=module.Contract()
    sr2=p.sigma**2+nu**2-2*rho*p.sigma*nu
    sr=math.sqrt(sr2)
    cov=rho*p.sigma*nu-nu**2
    beta=cov/sr2
    mu=p.r-p.payout-p.sigma**2/2-g+nu**2/2
    law=module.Prices(replace(p,r=p.r-g,sigma=sr))
    q=p.r+p.premium
    recovery=p.recovery*law.boundary/p.maturity
    if min(law.par-recovery,law.c/(q-g)-recovery,law.boundary)<=0:
        raise ValueError("outside verified equity obstacle domain")

    def expected_index_survival(t,x):
        if t==0:
            return 1.
        scale=sr*math.sqrt(t)
        z0=x+mu*t
        def density(w):
            z=z0+scale*w
            yes=-math.expm1(-2*x*z/(sr2*t))
            conditional_mean=math.exp(g*t+beta*scale*w-.5*beta**2*sr2*t)
            return math.exp(-w*w/2)*conditional_mean*yes/math.sqrt(2*math.pi)
        lower = max(-12., -z0/scale)
        if lower >= 12.:
            return 0.
        return quad(density, lower, 12., epsabs=3e-13, epsrel=3e-12)[0]

    def bond(x):
        m=p.maturity
        def recovery_density(t):
            if t==0:
                return 0.
            cond=math.exp(g*t-beta*x-beta*mu*t-.5*beta**2*sr2*t)
            hit=x*math.exp(-(x+mu*t)**2/(2*sr2*t))/(sr*math.sqrt(2*math.pi*t**3))
            return math.exp(-q*t)*cond*hit
        coupons=law.c*quad(lambda t:math.exp(-q*t)*expected_index_survival(t,x),0,m,epsabs=1e-11)[0]
        par=law.par*math.exp(-q*m)*expected_index_survival(m,x)
        liquid=recovery*quad(recovery_density,0,m,epsabs=1e-12)[0]
        return coupons+par+liquid

    def pde(x,a):
        # log V, log A are independent numerical axes.
        l,s=math.log(a*law.boundary)+x,math.log(a)
        def value(i,j):
            return math.exp(j)*law.equity(i-j-math.log(law.boundary))
        h=2e-4
        v=value(l,s)
        vl=(value(l+h,s)-value(l-h,s))/(2*h)
        va=(value(l,s+h)-value(l,s-h))/(2*h)
        vll=(value(l+h,s)-2*v+value(l-h,s))/h**2
        vaa=(value(l,s+h)-2*v+value(l,s-h))/h**2
        vla=(value(l+h,s+h)-value(l+h,s-h)-value(l-h,s+h)+value(l-h,s-h))/(4*h**2)
        generator=(p.r-p.payout-.5*p.sigma**2)*vl+(g-.5*nu**2)*va+.5*p.sigma**2*vll+rho*p.sigma*nu*vla+.5*nu**2*vaa
        running=p.payout*math.exp(l)+a*(bond(x)-(1-p.tax)*p.coupon-law.par)
        return generator-p.r*v+running

    rows=[]
    for x in (.07,.2,.65):
        price=bond(x)
        rows.append(dict(log_margin=x,Q_quadrature_bond=price,effective_bond=law.bond(x),
                         difference=price-law.bond(x),two_state_pde_residuals=[pde(x,a) for a in (.7,1.8)]))
    return dict(g=g,index_vol=nu,rho=rho,effective_r=p.r-g,effective_vol=sr,
                normalized_wall=law.boundary,current_spot_reprice_wall=module.Prices(p).boundary,
                par_slack=law.par-recovery,coupon_slack=law.c/(q-g)-recovery,rows=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("pricing",type=Path)
    args=parser.parse_args()
    m=get_reference(args.pricing)
    cases=[evaluate(m,*spec) for spec in ((0.,0.,0.),(.015,0.,0.),(.015,.12,-.65),(.015,.12,0.),(.015,.12,.65),(-.01,.18,.4))]
    price_err=max(abs(x["difference"]) for c in cases for x in c["rows"])
    pde_err=max(abs(v) for c in cases for x in c["rows"] for v in x["two_state_pde_residuals"])
    if price_err>1e-8 or pde_err>4e-4:
        raise ArithmeticError((price_err,pde_err))
    print(json.dumps(dict(cases=cases,max_bond_absolute_error=price_err,max_two_state_equity_pde_residual=pde_err),indent=2))
