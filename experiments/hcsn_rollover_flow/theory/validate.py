"""Executable checks for DERIVATION.md. Prints strict JSON on success."""
import json
from dataclasses import replace
from math import exp,pi,sqrt
import numpy as np
from scipy.integrate import quad,solve_ivp
from scipy.optimize import brentq
from .hx import HX
from .contact import match,debt,indexed,original_hit
from .oscillator import Oscillator
from .return_map import candidate,ReturnMap


def calibration():
    rows=[]
    for xi in [0.,1.,2.,4.]:
        p=HX(m=1.,C=6.39,P=61.68,xi=xi)
        E,Ex,F,Fx,G,Gx,d,dx=p.raw(np.log(100./p.B))
        y=brentq(lambda y:-p.C*np.expm1(-y)/y+p.P*np.exp(-y)-d,.001,1.)
        rows.append(dict(xi=xi,B=p.B,equity=float(E),debt=float(d),
                         spread_bp=1.e4*(y-p.r),hit=float(F)))
    for row,y in zip(rows[1:],[330.,499.6,853.]):
        assert abs(row["spread_bp"]-y)<.5
    return rows


def checks():
    # Independent inverse-Gaussian first-hit density on the positive half-line.
    errors=dict(hit=0.,discount=0.,gradient=0.,equity_ode=0.,debt_ode=0.,
                smooth_fit=0.,scale=0.,aggregate_vintages=0.,affine=0.)
    def compare(key,x):
        value=np.max(np.abs(x))
        assert np.isfinite(value)
        errors[key]=max(errors[key],value)
    x=np.r_[.025,.1,.3,.7,1.5]
    for p in [HX(),HX(xi=0),HX(xi=1.e-7),HX(m=1.,C=6.39,P=61.68),match(),
              HX(sigma=.4),HX(delta=.07,sigma=.3)]:
        E,Ex,F,Fx,G,Gx,d,dx=p.raw(x)
        for t,f,g in zip(x,F,G):
            def dens(s):
                return t*exp(-(t+p.a*p.sigma**2*s)**2/(2*p.sigma**2*s))/(p.sigma*sqrt(2*pi*s**3))
            compare("hit",f-quad(dens,0.,p.m,epsabs=1.e-12,epsrel=1.e-12)[0])
            compare("discount",g-quad(lambda s:dens(s)*exp(-p.q*s),0.,p.m,epsabs=1.e-12,epsrel=1.e-12)[0])
        step=1.e-4
        def diff(func):
            return (func(x-2*step)-8*func(x-step)+8*func(x+step)-func(x+2*step))/(12*step)
        deriv=diff(lambda u:np.array(p.raw(u)))
        compare("gradient",deriv[::2]-np.array([Ex,Fx,Gx,dx]))
        compare("equity_ode",p.sigma**2*(p.a*Ex+.5*deriv[1])+p.delta*p.B*np.exp(x)
                -(1-p.tax)*p.C+d-p.p-p.r*E)
        V,Vx,Vinf=debt(p,x)
        Vxx=diff(lambda u:debt(p,u)[1])
        compare("debt_ode",p.sigma**2*(p.a*Vx+.5*Vxx)+p.C+p.p-d-p.q*V)
        # Integrate a vintage with residual time s but issuance intensity
        # and recovery fixed at values for full maturity m.
        for t,val in zip(x,V):
            def vintage(s):
                temp=replace(p,m=s)
                _,_,f,_,g,_,_,_=temp.raw(t)
                return p.w+exp(-p.q*s)*(p.p-p.w)*(1-f)-p.J*g
            compare("aggregate_vintages",quad(vintage,0.,p.m,epsabs=1.e-10,epsrel=1.e-11)[0]-val)
        # Check actual limiting slope from the interior, where no contact
        # value or derivative is forced by the implementation.
        h=1.e-4
        compare("smooth_fit",3*p.raw(h)[1]-3*p.raw(2*h)[1]+p.raw(3*h)[1])
        p2=replace(p,C=p.C*1.9,P=p.P*1.9)
        compare("scale",np.r_[p2.B-1.9*p.B,p2.raw(x)[0]-1.9*E,p2.raw(x)[6]-1.9*d])
        other=replace(p,C=p.C*.9,P=p.P*1.1)
        mid=replace(p,C=p.C*.95,P=p.P*1.05)
        compare("affine",np.array(mid.raw(x))-.5*(np.array(p.raw(x))+np.array(other.raw(x))))
    assert max(errors.values())<2.e-6,errors
    return errors


def moving():
    p=HX()
    drift,vol,corr=.02,.15,.4
    t=indexed(p,drift,vol,corr)
    V,Y=90.,1.2
    x=np.log(V/(Y*t.B))
    E,Ex,F,_,G,_,d,_=t.raw(x)
    mu=p.r-p.delta
    flow=p.delta*V+Y*(d-t.p-(1-t.tax)*t.C)
    def f(v,y):
        return y*t.raw(np.log(v/(y*t.B)))[0]
    # Two-asset generator on the unscaled variables, finite differences only.
    def residual(e):
        dv,dy=V*e,Y*e
        z=f(V,Y)
        gv=(f(V+dv,Y)-f(V-dv,Y))/(2*dv)
        gy=(f(V,Y+dy)-f(V,Y-dy))/(2*dy)
        hv=(f(V+dv,Y)+f(V-dv,Y)-2*z)/dv**2
        hy=(f(V,Y+dy)+f(V,Y-dy)-2*z)/dy**2
        mix=(f(V+dv,Y+dy)-f(V+dv,Y-dy)-f(V-dv,Y+dy)+f(V-dv,Y-dy))/(4*dv*dy)
        return mu*V*gv+drift*Y*gy+.5*(p.sigma*V)**2*hv+.5*(vol*Y)**2*hy+(
            corr*p.sigma*vol*V*Y*mix)-p.r*z+flow
    err=(4*residual(.001)-residual(.002))/3
    assert abs(err)<2.e-6
    return dict(ratio_boundary=t.B,actual_boundary=t.B*Y,frozen=p.B*Y,
                transformed_vol=t.sigma,original_hit=float(original_hit(p,t,drift,vol,x)),
                weighted_hit=float(F),two_asset_residual=err)


def oscillators():
    res={}
    for risk in ["first_passage","shortfall","aggregate"]:
        o=(replace(candidate(),gain=2.) if risk=="aggregate" else Oscillator(risk=risk))
        hopf=o.hopf()
        assert hopf["lyapunov"]*(1 if risk=="aggregate" else -1)>0
        general=o.measure(o.simulate(330.,rtol=2.e-10,atol=1.e-12))
        assert general["threshold_crossings"]==2 and general["section_error"]<1.e-7
        # The cubic return increment divided by T*a^3 tends to the predicted
        # first Lyapunov coefficient at criticality (upward velocity omega*a).
        critical=replace(o,gain=hopf["gain_critical"])
        ret=ReturnMap(critical,n=0)
        estimates=[]
        for amp in [.002,.001,.0005]:
            om=hopf["omega"]
            test=ret.run(om*amp)
            estimates.append(test["return_error"]/(om*amp**3*test["period"]))
        assert abs(estimates[-1]-hopf["lyapunov"])<.1
        res[risk]=dict(hopf=hopf,cycle=general,lyapunov_return=estimates)
    return res


def bistable():
    o=candidate()
    interp=ReturnMap(o,n=16384)
    raw=ReturnMap(o,n=0)
    probe=[]
    for lo,hi in [(.014,.016),(.055,.065)]:
        candidate_root=interp.root(lo,hi)
        off=candidate_root["offset"]
        check=raw.run(off)
        assert abs(check["return_error"])<1.e-8
        probe.append(check)
    inner,outer=probe
    assert inner["return_derivative"]>1>outer["return_derivative"]>0
    assert inner["x_min"]>0>outer["x_min"]
    assert np.max(np.linalg.eigvals(o.equilibrium()[1]).real)<0
    return dict(trace=float(np.trace(o.equilibrium()[1])),inner=inner,outer=outer)


def main():
    report=dict(calibration=calibration(),checks=checks(),moving=moving(),
                cycles=oscillators(),bistability=bistable())
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
