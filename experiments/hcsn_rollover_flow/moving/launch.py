"""Recover every gain and initial recovery from an observed launch, before lock."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicHermiteSpline
from .response import Cell

FILE=Path(__file__).with_suffix(".json")
N=1024
T=.25
OBS=4096


def clip(q):
    lower,upper=np.expm1([-.23,.17])
    a=lower-np.expm1(-.25)
    b=np.expm1(.19)-upper
    l=np.clip(lower-q,0,2*a)
    u=np.clip(q-upper,0,2*b)
    return np.clip(q,lower,upper)-l+l*l/(4*a)+u-u*u/(4*b)


def table(resolution):
    c=Cell(.001,True)
    x=np.linspace(-.5,.5,resolution+1)
    k,r,dk,dr=c.terms(x)
    f=-k*(x-.05)-r
    df=-k-(x-.05)*dk-dr
    return CubicHermiteSpline(x,np.c_[f,r],np.c_[df,dr],extrapolate=False)


def launch(g,h,res):
    field=table(res)
    def rhs(t,z):
        x=z[:N+1]
        slow=z[N+1:]
        f,r=field(x).T
        q=np.expm1(x-.05)
        v=f+slow
        v[1:]+=g*(clip(q[:-1])-q[1:])
        return np.r_[v,.03*(r-slow)]
    x=.05+np.where(np.arange(N+1)%2,-.065,.065)
    x[0]=.105
    out=solve_ivp(rhs,[0,T],np.r_[x,h],method="DOP853",rtol=1e-12,atol=1.e-14,
                  max_step=T/64,dense_output=True)
    assert out.success
    t=np.linspace(0,T,OBS+1)
    q=np.empty((len(t),N+1))
    for i in range(0,len(t),128):
        s=slice(i,i+128)
        q[s]=np.expm1(out.sol(t[s])[:N+1].T-.05)
    return q


def fit(q,eta,field):
    # Only scalar observations, receiver gain upper bound 12, and the contract enter here.
    n=len(q)-1
    dt=T/n
    x=.05+np.log1p(q[:,1:])
    assert x.min()>-.33 and x.max()<.33
    rows=[]
    for stop in (n//4,n):
        t=dt*stop
        a=-np.expm1(-.03*t)/.03
        b=0.
        y=x[stop]-x[0]
        for first in range(0,stop+1,128):
            ix=np.arange(first,min(stop+1,first+128))
            weights=np.where((ix==0)|(ix==stop),dt*.5,dt)
            f,r=field(x[ix]).transpose(2,0,1)
            y-=weights@(f+(-np.expm1(-.03*(t-ix*dt)))[:,None]*r)
            b+=weights@(clip(q[ix,:-1])-q[ix,1:])
        err=(2.94+28*t)*eta+t*dt*dt*92000/12
        rows.append((a,b,y,err))
    (a,b,y,r),(c,d,z,s)=rows
    det=a*d-b*c
    if np.min(abs(det))<1.e-12:
        raise ValueError("Unidentifiable edge")
    return ((a*z-c*y)/det,(d*y-b*z)/det,
            (a*s+c*r)/abs(det),(abs(b)*s+abs(d)*r)/abs(det),abs(det))


def main():
    rng=np.random.default_rng(122003)
    g=rng.uniform(5.,12.,N)
    h=rng.uniform(.065,.185,N+1)
    h[0]=Cell(.001,True).equilibrium()[0][1]
    q=launch(g,h,32768)
    other=launch(g,h,65536)
    disagreement=float(abs(q-other).max())
    assert disagreement<1.e-9
    del other
    err=rng.uniform(-1.,1.,q.shape)
    field=table(16384)
    cases=[]
    for stride,eta in ((16,0.),(4,0.),(1,0.),(1,1.e-7),(1,1.e-6),(1,1.e-5)):
        m=q[::stride]+eta*err[::stride]
        g1,h1,b1,b2,det=fit(m,eta,field)
        assert np.all(abs(g1-g)<b1) and np.all(abs(h1-h[1:])<b2)
        cases.append(dict(steps=len(m)-1,noise=eta,
                          min_det=float(det.min()),max_gain_abs=float(abs(g1-g).max()),
                          max_initial_abs=float(abs(h1-h[1:]).max()),
                          bound_gain=float(b1.max()),bound_initial=float(b2.max())))
    try:
        fit(np.zeros((9,N+1)),0,field)
    except ValueError as exc:
        assert str(exc)=="Unidentifiable edge"
    else:
        raise AssertionError("Synchronized rest must be rejected")
    return dict(edges=N,integrator_difference=disagreement,trials=cases)


def verify(data):
    assert data["edges"]==N and len(data["trials"])==6
    assert data["integrator_difference"]<1.e-9
    for row in data["trials"]:
        assert row["min_det"]>1.e-6
        assert 0<row["max_gain_abs"]<row["bound_gain"]
        assert 0<row["max_initial_abs"]<row["bound_initial"]


if __name__=="__main__":
    assert __debug__
    if "--summary" not in sys.argv:
        result=main()
        verify(result)
        if "--write" in sys.argv:
            FILE.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        print(result)
        ref=json.loads(FILE.read_text())
        for a,b in zip(result["trials"],ref["trials"],strict=True):
            for key in a:
                assert np.isclose(a[key],b[key],rtol=1.e-6,atol=2.e-9)
    verify(json.loads(FILE.read_text()))
    print("Checked 1024 link gains and unknown slow states.")
