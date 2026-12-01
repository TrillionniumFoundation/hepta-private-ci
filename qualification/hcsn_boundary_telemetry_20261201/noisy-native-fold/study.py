"""Noisy firing response of the exact #7750 rollover equity/short-debt excitability cell."""
import argparse
import hashlib
import json
from math import pi,sqrt
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import quad
from scipy.interpolate import CubicSpline
from scipy.special import airy

RESET=.65
HOLD=.05
XMAX=1.3
XC=.40406905540947946820
UC=.50547760608801591821
KAPPA=16.61501519023879487/2

def load_force(root):
    sys.path.insert(0,str(root/'contract-edit'))
    from contract_edit import smooth_contract,prices
    cell,_=smooth_contract(.6,premium=.08)
    def direct(x):
        e,l=prices(cell,x)
        return x+.1*e+.6*l*l/(l*l+.03**2)
    grid=np.linspace(0,XMAX,8001)
    table=np.array([direct(x) for x in grid])
    cs=CubicSpline(grid,table)
    rng=np.random.default_rng(65101)
    checks=rng.uniform(0,XMAX,120)
    error=float(max(abs(cs(checks)-[direct(x) for x in checks])))
    assert error<2e-10 and abs(direct(XC)-UC)<1e-12
    return cs,dict(native_cell=dict(boundary=cell.boundary,coupon=cell.coupon,face=cell.face),
        interpolant_max_check_error=error,field_at_critical=direct(XC),curvature=float(cs(XC,2)),
        source_sha256={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in ['contract-edit/contract_edit.py','theory/he_xiong_reference.py','native-excitability/experiment.json']})

def phi_moments(b):
    """integrals I0,I1,I2 of t^k exp(-b t), and exp(-b), on t in [0,1]."""
    i0=np.empty_like(b);i1=i0.copy();i2=i0.copy();e=np.exp(-b)
    short=abs(b)<.025;long=~short
    if np.any(long):
        q=b[long]
        i0[long]=-np.expm1(-q)/q
        i1[long]=(i0[long]-e[long])/q
        i2[long]=(2*i1[long]-e[long])/q
    q=b[short]
    for k,target in enumerate([i0,i1,i2]):
        val=np.ones_like(q)/(k+1);term=np.ones_like(q)
        for j in range(1,10):
            term*=(-q)/j;val+=term/(j+k+1)
        target[short]=val
    return e,i0,i1,i2

def native_time(force,u,D,n,velocity_sensitivity=None):
    # D-dependent sinh spacing resolves the bottleneck while retaining the true force far away.
    ell=(D/KAPPA)**(1/3)
    knots=np.arcsinh((np.array([0.,RESET,XMAX])-XC)/ell)
    z=np.r_[np.linspace(knots[0],knots[1],n//2+1),np.linspace(knots[1],knots[2],n//2+1)[1:]]
    grid=XC+ell*np.sinh(z)
    grid[[0,n//2,-1]]=[0.,RESET,XMAX]
    h=np.diff(grid)
    mid=(grid[1:]+grid[:-1])/2
    beta=(force(mid)-u)*h/D
    e,v0,v1,v2=phi_moments(beta)
    # Exact segment integrals for piecewise constant force; gradients evaluated analytically.
    dx=h/D
    source=dx*v0
    ds=dx if velocity_sensitivity is None else dx*velocity_sensitivity(mid)
    dsource=dx*ds*v1
    m0=h*dx*(v0-v1);m1=h*dx*ds*(v1-v2)
    p=dp=total=gradient=0.
    for i in range(n-1,-1,-1):
        if i<n//2:
            total+=m0[i]+h[i]*v0[i]*p
            gradient+=m1[i]+h[i]*(v0[i]*dp+ds[i]*v1[i]*p)
        dp=dsource[i]+e[i]*(dp+ds[i]*p)
        p=source[i]+e[i]*p
    return total,gradient

def crossover(a):
    # q=z^2 removes the endpoint q^{-1/2}.
    T=2*np.sqrt(pi)*quad(lambda z:np.exp(a*z*z-z**6/12),0,8,epsabs=1e-12,epsrel=2e-13)[0]
    Tp=2*np.sqrt(pi)*quad(lambda z:z*z*np.exp(a*z*z-z**6/12),0,8,epsabs=1e-12,epsrel=2e-13)[0]
    ai,aip,bi,bip=airy(a)
    assert abs(T/(pi*pi*(ai*ai+bi*bi))-1)<1e-11
    assert abs(Tp/(2*pi*pi*(ai*aip+bi*bip))-1)<1e-11
    return float(T),float(Tp)

def simulations(force,u,D,a,dt,n,seed):
    rng=np.random.default_rng(seed)
    x=np.full(n,RESET);ids=np.arange(n)
    completed=np.zeros(n)
    max_seen=RESET
    for step in range(int(1400/dt)):
        if not len(ids):break
        new=x+(u-force(x))*dt+np.sqrt(2*D*dt)*rng.normal(size=len(x))
        max_seen=max(max_seen,float(max(new)))
        positive=new>0;safe=np.maximum(new,0)
        # Conditional on endpoints for frozen drift within the step, the bridge-hit probability is exact.
        event=(~positive)|(rng.random(len(x))<np.exp(-x*safe/(D*dt)))
        completed[ids[event]]=(step+.5)*dt
        ids=ids[~event];x=new[~event]
    assert len(ids)==0 and max_seen<XMAX
    return dict(alpha=a,dt=dt,n=n,mean_active=completed.mean(),se=completed.std(ddof=1)/np.sqrt(n),
        max_observed_state=max_seen,censored=len(ids),median_active=np.median(completed),longest=completed.max())

def run(root):
    H,info=load_force(root)
    rows=[]
    for D in [1e-3,1e-4,1e-5,1e-6,1e-7,1e-8,1e-9]:
        bscale=KAPPA**(1/3)*D**(2/3);tscale=KAPPA**(-2/3)*D**(-1/3)
        for a in [-2.,-1.,0.,1.,2.]:
            u=UC+a*bscale
            exact,g=native_time(H,u,D,32768)
            coarse,gc=native_time(H,u,D,16384)
            expected,expected_g=crossover(a)
            # Independent input perturbations for the backward gradient.
            da=1e-4
            plus=native_time(H,u+bscale*da,D,16384)[0]
            minus=native_time(H,u-bscale*da,D,16384)[0]
            fd=(plus-minus)/(2*bscale*da)
            # Use H(x)>=u_c on [0,reset] and H(x)>=x on [reset,∞).
            lower=-(max(0,u-UC))*RESET+(XMAX**2-RESET**2)/2-u*(XMAX-RESET)
            logtail=np.log(RESET/(XMAX-u))-lower/D
            assert lower>0
            rows.append(dict(D=D,alpha=a,u=u,active_mean=exact,rate=1/(HOLD+exact),dmean_du=g,
                drate_du=-g/(HOLD+exact)**2,dimensionless_time=exact/tscale,universal_time=expected,
                normalized_time_ratio=exact/(tscale*expected),normalized_gradient_ratio=g*bscale/(tscale*expected_g),
                mesh_relative_time=abs(exact-coarse)/exact,mesh_relative_gradient=abs(g-gc)/g,
                fd_relative_to_same_mesh=abs(gc-fd)/gc,log_absolute_tail_bound=logtail))
    paths=[]
    for j,a in enumerate([-1.,0.,.75]):
        D=1e-3;u=UC+a*KAPPA**(1/3)*D**(2/3)
        expected,g=native_time(H,u,D,32768)
        for k,dt in enumerate([.01,.005]):
            result=simulations(H,u,D,a,dt,1800,65110+2*j+k)
            result.update(u=u,D=D,native_exact_active=expected,standardized_mean_error=(result['mean_active']-expected)/result['se'])
            paths.append(result)
    return dict(protocol_sha256=hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
        source=info,critical=dict(location=XC,input=UC,kappa=KAPPA,universal_zero=crossover(0)),
        curves=rows,stochastic_paths=paths)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('native_root',type=Path)
    print(json.dumps(run(p.parse_args().native_root),indent=2,allow_nan=False))
