"""Backward finite-difference PDE and tangent PDE for a reset Doob diffusion."""
import json
from pathlib import Path

import numpy as np
from scipy.linalg.lapack import dgttrf, dgttrs
from scipy.signal import fftconvolve


def solve(*, dx, dt, bound, eta, tangent=True):
    a=.45
    tmax=1.
    xstart=.35
    reset=.24
    delay=.08
    grid=np.arange(1,int(round(bound/dx)))*dx
    id0=int(round(xstart/dx))-1
    idr=int(round(reset/dx))-1
    assert np.isclose(grid[id0],xstart) and np.isclose(grid[idr],reset)
    h=np.exp(grid)+(1+eta)*np.exp(-grid)
    drift=a*a*(np.exp(grid)-(1+eta)*np.exp(-grid))/h
    db=-2*a*a/(h*h)
    lower=a*a/(2*dx*dx)-drift/(2*dx)
    upper=a*a/(2*dx*dx)+drift/(2*dx)
    diag=-(lower+upper)
    assert min(lower.min(),upper.min())>0
    def action(y,wall):
        z=diag*y
        z[1:]+=lower[1:]*y[:-1]
        z[:-1]+=upper[:-1]*y[1:]
        z[0]+=lower[0]*wall
        return z
    def drift_tangent(y):
        padded=np.r_[1.,y,0.]
        return db*(padded[2:]-padded[:-2])/(2*dx)
    half=dt/2
    *factors,info=dgttrf(-half*lower[1:],1-half*diag,-half*upper[:-1])
    assert info==0
    def implicit(rhs):
        z,fail=dgttrs(*factors,rhs[:,None])
        assert fail==0
        return z[:,0]
    u=np.zeros_like(grid)
    w=np.zeros_like(grid)
    steps=int(round(tmax/dt))
    idx=[id0,idr]
    F=np.zeros((2,steps+1))
    f=np.zeros_like(F)
    G=np.zeros_like(F)
    g=np.zeros_like(F)
    for k in range(1,steps+1):
        if k==1:
            # Two half backward-Euler steps damp the incompatible corner.
            for _ in range(2):
                rhs=u.copy();rhs[0]+=half*lower[0]
                u=implicit(rhs)
                if tangent: w=implicit(w+half*drift_tangent(u))
        else:
            rhs=u+half*action(u,1)
            rhs[0]+=half*lower[0]
            nxt=implicit(rhs)
            if tangent:
                w=implicit(w+half*(action(w,0)+drift_tangent(u)+drift_tangent(nxt)))
            u=nxt
        F[:,k]=u[idx]
        f[:,k]=action(u,1)[idx]
        if tangent:
            G[:,k]=w[idx]
            g[:,k]=(action(w,0)+drift_tangent(u))[idx]
    def convolution(x,y):
        # Both kernel values at t=0 and both CDF values at t=0 vanish
        # at the strictly positive initial distances. Thus trapezoidal
        # endpoint corrections are identically zero in these convolutions.
        return fftconvolve(x,y)[:steps+1]*dt
    two=convolution(f[0],F[1])
    three=convolution(two,f[1])
    dtwo=convolution(g[0],F[1])+convolution(f[0],G[1])
    dthree=convolution(dtwo,f[1])+convolution(two,g[1])
    k2=int(round((tmax-delay)/dt))
    k3=int(round((tmax-2*delay)/dt))
    return dict(P=[float(F[0,-1]),float(two[k2]),float(three[k3])],
                dP_deta=[float(G[0,-1]),float(dtwo[k2]),float(dthree[k3])] if tangent else None,
                min_density=float(f.min()))


def main():
    configs=[(.01,.0005,3),(.005,.00025,3),(.0025,.000125,3),(.00125,.0000625,3),
             (.0025,.000125,4),(.0025,.00025,3)]
    results=[]
    for dx,dt,bound in configs:
        results.append({"dx":dx,"dt":dt,"bound":bound,**solve(dx=dx,dt=dt,bound=bound,eta=3)})
    step=1.e-4
    pairs=[solve(dx=.0025,dt=.000125,bound=3,eta=3+s*step,tangent=False)["P"] for s in (-1,1)]
    fd=(np.array(pairs[1])-np.array(pairs[0]))/(2*step)
    err=max(abs(fd-np.array(results[2]["dP_deta"])))
    assert err<1e-7
    # Refine space and time together at fixed ratio, inspect observed changes.
    rich={}
    for name in ("P","dP_deta"):
        vals=[np.array(r[name]) for r in results[:4]]
        rich[name]=(vals[-1]+(vals[-1]-vals[-2])/3).tolist()
        rich[name+"_last_grid_difference"]=abs(vals[-1]-vals[-2]).tolist()
        rich[name+"_empirical_orders"]=(np.log(abs((vals[-2]-vals[-3])/(vals[-1]-vals[-2])))/np.log(2)).tolist()
    out=dict(parameters=dict(a=.45,eta=3,x0=.35,d=.24,refractory=.08,T=1),grids=results,
             eta_central_step=step,eta_central_derivatives=fd.tolist(),max_tangent_finite_difference_error=float(err),
             richardson=rich)
    Path("pde_results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(json.dumps(out,indent=2))


if __name__=="__main__":
    main()
