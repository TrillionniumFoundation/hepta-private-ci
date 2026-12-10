"""Recovered exact physical two-stage decoder and VJP for frozen R14 parameters."""
import os, json
from pathlib import Path
import numpy as np
from scipy.special import expit
root=Path(__file__).resolve().parents[3]
eta=1.5/(np.exp(.5)+.5/np.e)
tau=-np.log(eta)
rootfile=root/'clocked_control/ANALYTIC_RESULT.json'
zeta=complex(*map(float,json.loads(rootfile.read_text())['spectral']['root']))
Y0=-np.log(np.cosh(.9))
def wall(a):return 1.-np.arccosh(np.e*np.cosh(1.-a))
def prime(a):return np.e*np.sinh(1.-a)/np.sinh(1.-wall(a))
def feedback(a):
    beta=-1.-np.log(np.cosh(1.-a))
    h=3.*np.exp(beta-Y0)
    p=np.exp(.5*beta)
    v=.008*zeta*np.exp(zeta*beta)
    return h*(p-v.real),h*(1.5*p-((1.+zeta)*v).real)*np.tanh(1.-a)
off=feedback(.35)[0]
def emit(z):
    a=.2+.3*expit(z)
    for _ in range(4):
        u,d=feedback(a)
        y=expit(z+u-off)
        f=.3*y*(1.-y)
        a-=(a-.2-.3*y)/(1.-f*d)
    b=wall(a)
    return b,f/(1.-f*d)*np.e*np.sinh(1.-a)/np.sinh(1.-b)
def decode(b):
    a=1.-np.arccosh(np.cosh(1.-b)/np.e)
    return a,np.sinh(1.-b)/(np.e*np.sinh(1.-a))
def exact(a):
    b=wall(a)
    u=.5*(1.-a)
    v=.5*(1.-b)
    f=np.cosh(.45)/np.cosh(v)
    q=eta**.25*np.cosh(u)/np.cosh(v)
    r=.5*np.tanh(v)*np.e*np.sinh(1.-a)/np.sinh(1.-b)
    s=(1.+q)*(1.+q*q)
    return f*s,f*(r*s+(r-.5*np.tanh(u))*q*(1.+q*(2.+3.*q)))
h0=exact(.35)[0]
const=np.cosh(.9)/(1.-eta/np.e)
o0=const/np.cosh(1.-wall(.35))
def output_layer(b):
    k=const/np.cosh(1.-b)
    return (k-o0)/.025,k*np.tanh(1.-b)/.025
def event_layer(b,U,lam):
    a,da=decode(b)
    G,T=exact(a)
    if lam:
        times,dt=sample_times(a,U)
        ev=np.exp(-.25*times)
        G=(1.-lam)*G+lam*ev.sum(-1).mean(-1)
        T=(1.-lam)*T-.25*lam*(ev*dt).sum(-1).mean(-1)
    return (G-h0)/.05,T*da/.05


def first(a,U,repeated=False):
    """Implicit quantile derivative for the reflected Brownian first passage."""
    from scipy.special import erfc
    a,U=np.broadcast_arrays(a,U)
    L=1.-wall(a)
    dL=-prime(a)
    y=(1.-a) if repeated else np.full_like(L,.9)
    r=y/L
    dr=((-1. if repeated else 0.)-r*dL)/L
    P=np.maximum(U,np.nextafter(0.,1.))
    S=1.-U
    assert np.all(S>0.)
    # Normalize the interval to [0,1]. Separate at normalized time .15.
    def small(r,u,der=False):
        k=np.sqrt(4*u)
        F=np.zeros_like(u)
        dF=np.zeros_like(u)
        f=np.zeros_like(u)
        for j in range(3):
            for s in (-1.,1.):
                x=(2*j+1+s*r)/k
                sign=(-1.)**j
                F+=sign*erfc(x)
                if der:
                    t=np.exp(-x*x)*sign/np.sqrt(np.pi)
                    dF-=2.*t*s/k
                    f+=t*x/u
        return (F,dF,f) if der else F
    def large(r,u,der=False):
        S=np.zeros_like(u)
        dS=np.zeros_like(u)
        f=np.zeros_like(u)
        for j in range(5):
            k=(j+.5)*np.pi
            t=2.*(-1.)**j*np.exp(-k*k*u)
            v=t*np.cos(k*r)/k
            S+=v
            if der:
                dS-=t*np.sin(k*r)
                f-=v*k*k
        return (S,dS,f) if der else S
    flag=P<small(r,np.full_like(r,.15))
    out=np.zeros_like(P)
    dout=np.zeros_like(P)
    for short,fn in ((True,small),(False,large)):
        ix=flag==short
        if not ix.any():continue
        t=r[ix]
        b=P[ix] if short else S[ix]
        l=np.full_like(t,0. if short else .15)
        h=np.full_like(t,.15 if short else 18.)
        for _ in range(52):
            m=.5*(l+h)
            go=(fn(t,m)<b) if short else (fn(t,m)>b)
            l=np.where(go,m,l)
            h=np.where(go,h,m)
        m=(l+h)*.5
        v,d,f=fn(t,m,True)
        out[ix]=m
        dout[ix]=-d/f
    return out*L*L,2.*L*dL*out+L*L*dout*dr

def sample_times(a,U):
    a=np.asarray(a)[...,None,None]
    t,d=first(a,U[...,:1])
    q,e=first(a,U[...,1:],True)
    return (np.cumsum(np.concatenate((t,q+tau),axis=-1),axis=-1),
            np.cumsum(np.concatenate((d,e),axis=-1),axis=-1))

