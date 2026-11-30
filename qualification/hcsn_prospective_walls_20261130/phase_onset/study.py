"""Check saddle-node onset and the differentiability of the regenerative output."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad,solve_ivp,solve_bvp
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize_scalar,brentq
from scipy.special import exprel

RESET=.30;RHO=.15

def financial_quotes(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!='fa4dc01ed6adfd9946abba3eb2b989ae0ee46943c92f1584df605e66890c96f5':
        raise ValueError('wrong financial model')
    sys.path.insert(0,str(archive.resolve())+'/stage/hepta_spiking')
    from pricing import Contract,Prices
    z=Prices(Contract())
    x=np.linspace(0.,RESET,16385)
    e=np.tanh(np.array([z.equity(t) for t in x])/20)
    p=np.tanh(z.boundary/z.gamma*np.exp(-z.gamma*x)/20)
    return x,e,p,z


def critical(x,e,p):
    ratio=e*(RESET-x)/p;spl=CubicSpline(x,ratio)
    stationary=[z for z in spl.derivative().roots(extrapolate=False) if 1e-10<z<RESET-1e-10]
    top=max(stationary,key=spl);g=float(spl(top));curv=float(-spl(top,2)/2)
    assert curv>0 and len(stationary)==1
    return spl,top,g,curv


def slow_time(x,e,p,top,g,offset):
    b=CubicSpline(x,e*(RESET-x)-(g+offset)*p);inv=lambda u:1/(-b(u))
    a=quad(inv,0.,top,epsabs=1e-9,epsrel=3e-10,limit=600)[0]
    a+=quad(inv,top,RESET,epsabs=1e-9,epsrel=3e-10,limit=600)[0]
    def stop(t,y):return y[0]
    stop.terminal=True;stop.direction=-1
    sol=solve_ivp(lambda t,y:b(y),[0,1.02*a+1.],[RESET],rtol=1e-10,atol=1e-12,events=stop)
    assert len(sol.t_events[0])==1 and abs(sol.t_events[0][0]/a-1)<2e-5
    return a,float(sol.t_events[0][0])


def exprel_deriv(w):
    ans=np.empty_like(w);tiny=abs(w)<1e-3;u=w[tiny]
    ans[tiny]=.5+u/3+u*u/8+u**3/30+u**4/144
    u=w[~tiny];ans[~tiny]=((u-1)*np.exp(u)+1)/u**2
    return ans


def noisy_rate(x,e,p,g,D):
    # Within each interval integrate exp of the linear interpolation of the potential.
    h=x[1]-x[0];b=e*(RESET-x)-g*p
    w=.5*(b[1:]+b[:-1])*h/D;dw=-.5*(p[1:]+p[:-1])*h/D
    ew=np.exp(w);a=h*exprel(w);da=h*exprel_deriv(w)*dw
    H=np.zeros(len(x));Hg=np.zeros(len(x))
    for i in range(len(w)-1,-1,-1):
        H[i]=a[i]+ew[i]*H[i+1]
        Hg[i]=da[i]+ew[i]*(dw[i]*H[i+1]+Hg[i+1])
    m=(H.sum()-.5*H[0])*h/D;mg=(Hg.sum()-.5*Hg[0])*h/D
    r=1/(RHO+m);return float(r),float(-r*r*mg)


def reference_bvp(x,e,p,g,D):
    b=CubicSpline(x,e*(RESET-x)-g*p)
    nodes=np.linspace(0,RESET,180)
    def fun(t,y):return np.vstack([y[1],(-1-b(t)*y[1])/D])
    def bd(a,z):return np.array([a[0],z[1]])
    y=solve_bvp(fun,bd,nodes,np.zeros((2,len(nodes))),tol=2e-8,max_nodes=60000)
    if y.success:
        return float(1/(RHO+y.y[0,-1])),'collocation'
    # For large mean times the raw collocation residual exceeds its node budget.
    # Integrate the first-order derivative backwards from the reflecting wall instead.
    def reverse(t,u):
        return [u[1],(-1-b(t)*u[1])/D]
    alt=solve_ivp(reverse,(RESET,0.),[0.,0.],method='Radau',rtol=2e-9,atol=1e-10)
    if not alt.success:raise ValueError(alt.message)
    return float(1/(RHO-alt.y[0,-1])),'backward_Radau_after_collocation_limit'


def study(archive):
    x,e,p,base=financial_quotes(archive);shape,top,g,k=critical(x,e,p)
    px=float(np.interp(top,x,p));coef=px*math.sqrt(k)/np.pi
    exact=lambda xx:math.tanh(base.equity(xx)/20)*(RESET-xx)/math.tanh(base.boundary/base.gamma*math.exp(-base.gamma*xx)/20)
    opt=minimize_scalar(lambda v:-exact(v),bounds=(.04,.28),method='bounded',options={'xatol':1e-13})
    results=dict(x_critical=top,g_critical=g,point_quote_direct_maximization=dict(x=float(opt.x),g=-float(opt.fun)),risk_quote_response=px,minus_half_second_derivative=k,onset_rate_coefficient=coef,deterministic=[],noisy=[],profiles=[])
    for factor in (.5,.95,.999,1.,1.001,1.05):
        gain=g*factor;roots=[]
        if factor<1:roots=[brentq(lambda z:shape(z)-gain,0.,top),brentq(lambda z:shape(z)-gain,top,RESET)]
        if factor==1:roots=[top]
        results['profiles'].append(dict(gain=gain,factor=factor,roots=roots))
    for relative in (.2,.05,.01,.002,.0004,.00008,.000016):
        eps=relative*g;t,ref=slow_time(x,e,p,top,g,eps);r=1/(RHO+t)
        results['deterministic'].append(dict(relative_gap=relative,gap=eps,time=t,ode_time=ref,rate=r,relative_to_asymptote=r/(coef*math.sqrt(eps))))
    noise=[.04,.02,.01,.005,.0025,.00125]
    for vol in noise:
        D=vol**2/2
        for scale in (.98,1.,1.02):
            gain=g*scale;rate,dg=noisy_rate(x,e,p,gain,D);rc,gc=noisy_rate(x[::2],e[::2],p[::2],gain,D)
            h=1e-5*g;grad=(noisy_rate(x,e,p,gain+h,D)[0]-noisy_rate(x,e,p,gain-h,D)[0])/(2*h)
            rb,solver=reference_bvp(x,e,p,gain,D) if vol in (.04,.005,.00125) else (None,None)
            if rb is not None:assert abs(rate-rb)<2e-7
            assert abs(dg-grad)<4e-5*max(1,dg)
            results['noisy'].append(dict(sigma_neuron=vol,gain_factor=scale,rate=rate,drate_dgain=dg,fd_grad=grad,coarse_rate=rc,coarse_grad=gc,bvp=rb,independent_solver=solver))
    _,ct,cg,ck=critical(x,e,np.full_like(p,px))
    results['constant_risk_control']=dict(x_critical=ct,g_critical=cg,onset_rate_coefficient=px*math.sqrt(ck)/np.pi)
    results['curve']={'x':x[::128].tolist(),'equity_tanh':e[::128].tolist(),'put_tanh':p[::128].tolist(),'relative_gain_shape':shape(x[::128]).tolist()}
    return results

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('archive',type=Path);a=ap.parse_args()
    print(json.dumps(study(a.archive),indent=2,allow_nan=False))
