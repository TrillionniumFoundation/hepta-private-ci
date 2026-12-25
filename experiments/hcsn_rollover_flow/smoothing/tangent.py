"""Sensitivity of a fixed finite-horizon soft reconstruction to the 60 controls."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sparse.channel import settings
from sparse.packet import D,BUDGETS
from softgate.relax import DT,GAIN,terms,dynamics,run,gate,smooth_quantize,TQ,TAU
from .study import HERE,VARIANTS,MODES


def tangent(X,m,b,base,par,temp):
    theta,t,q=par
    tg,tq=VARIANTS[temp]
    limit,bits,_=b
    w=base*np.exp(t)
    scale=np.exp(theta)
    s=np.zeros_like(X[:,0]);x=s;h=s
    r0=terms(s,m,GAIN)[1] if m!='dpcm' else 0.
    xs=[]
    ds=dh=dx=np.zeros((*s.shape,3*D))
    eye=np.eye(3*D)
    dtheta,dwidth,dq=np.split(eye,3)
    def col(z):
        return np.asarray(z)[...,None]
    for j in range(X.shape[1]):
        p,h,(ps,ph,pq,hs,hh,hq)=dynamics(s,h,q,m,r0)
        dp=col(ps)*ds+ph*dh+col(pq)*dq
        dh=col(hs)*ds+hh*dh+col(hq)*dq
        u=X[:,j]-x
        du=-dx
        z=p+DT*u
        dz=dp+DT*du
        d,deriv=smooth_quantize(z,w,bits,temp=tq*TQ)
        dd=col(deriv)*dz+col(d-z*deriv)*dwidth
        g=scale*(u*u-((d-z)/DT)**2)
        dg=col(g)*dtheta+col(2.*scale)*(col(u)*du-col((d-z)/DT**2)*(dd-dz))
        a,v,den,_=gate(g,limit,tau=tg*TAU)
        da=col(v)*(dg-(col(v)*dg).sum(1,keepdims=True)/col(den))
        df=col(d-p)*da+col(a)*(dd-dp)
        ds=dp+df
        dx=dx+df/DT
        xs.append(dx)
        s=p+a*(d-p)
        x=x+a*(d-p)/DT
    return np.stack(xs,axis=1)


def verify(X,m,b,w,par,temp,J):
    rng=np.random.default_rng(1776)
    direction=rng.normal(size=par.shape)
    direction/=np.linalg.norm(direction)
    tg,tq=VARIANTS[temp]
    def f(p):
        return run(X,m,p,w,b,np.ones(D),tau=tg*TAU,temp=tq*TQ)[1]
    step=1e-5
    exact=J@direction.ravel()
    def central(h):
        return (f(par+h*direction)-f(par-h*direction))/(2*h)
    approx=(4*central(step)-central(2*step))/3.
    error=np.max(abs(exact-approx))
    assert error<2.e-6, (m,b,temp,error,np.max(abs(exact)))
    return error


def study(root,out):
    x=data(root)[0][:PREFIX]
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    X=k*(x[:64,1:]-x[:64,:1])
    table=read(out/'parameters.csv')
    rows=[]
    for b in BUDGETS:
        for m in MODES:
            base=settings(x,m,b[1],k)
            for temp in VARIANTS:
                r=next(z for z in table if z['mode']==m and z['temp']==temp and
                                z['arm']=='reference'and int(z['limit'])==b[0])
                par=np.array([[float(r[f'{key}{i:02}'])for i in range(D)]
                              for key in ('priority','width','scale')])
                J=tangent(X,m,b,base,par,temp)
                error=verify(X[:8],m,b,base,par,temp,J[:8])
                norms=np.linalg.svd(J,compute_uv=False)[...,0]
                rows.append(dict(limit=b[0],mode=m,temp=temp,check=error,median=np.median(norms),
                                 p95=np.quantile(norms,.95),peak=norms.max()))
    save(out/'differential.csv',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    study(args.root,args.output)
