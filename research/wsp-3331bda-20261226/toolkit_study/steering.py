"""Independent protected steering and gate-weighted variant. Pure numpy, FP64 solves."""
import numpy as np
from time import process_time_ns as clock
EPS=1e-6

def rms(h,norm):
    return h*(1.+norm)/np.sqrt(np.mean(h*h,axis=1,keepdims=True)+EPS)

def feature(h,norm,gate,up,observed=None):
    """Three equal-length sets. Read v from residual approximation or recorded norm."""
    h=np.asarray(h,dtype='d')
    assert h.ndim==2 and len(h)%3==0 and np.isfinite(h).all()
    k=len(h)//3
    x=rms(h,norm) if observed is None else np.asarray(observed,dtype='d')
    assert x.shape==h.shape and k>0
    xp,xn,xb=np.split(x,3)
    weight=np.repeat([1.,2.5,2.5],k)
    z=x*np.sqrt(weight[:,None])
    gram=z@z.T
    tau=.12*np.trace(gram)/len(z)+EPS
    v=z.T@np.linalg.solve(gram+tau*np.eye(len(z)),np.repeat([1.,0.,0.],k))
    contrast=(xp-xn).mean(0)
    if contrast@v<=1e-8:
        v=contrast+.5*(xn-xb).mean(0)
    v/=max(float(contrast@v),1e-8)
    raw=(xp.mean(0)@gate.T)
    # Background penalty is identical in both solvers.
    protection=np.sqrt(np.mean(((xb@gate.T)*(xb@up.T))**2,axis=0)+1e-12)
    d=1/(1+.5*protection/(protection.mean()+1e-8))
    nominal=.72*raw if np.mean(raw**2)>1e-16 else np.ones_like(raw)
    return dict(x=x,k=k,v=v,nominal=nominal,diagonal=d,scale=.9*np.linalg.norm(h[:k],axis=1).mean())

def cg(A,t,ridge,steps=128):
    """Fletcher-Reeves applied to ||Az-t||^2 + ridge ||z||^2 with exact line steps."""
    z=np.zeros(A.shape[1])
    r=A.T@t
    p=r.copy()
    start=rr=r@r
    assert start>0 and ridge>0
    for j in range(steps):
        ap=A@p
        step=rr/(ap@ap+ridge*(p@p))
        z+=step*p
        # Recompute gradient via the complete forward-residual and backward pullback.
        r=A.T@(t-A@z)-ridge*z
        current=r@r
        if current<=start*1e-24:break
        p=r+(current/rr)*p
        rr=current
    return z,j+1,float(np.sqrt(current/start))

def write(f,down,target,observed_gate=None,gradient=False):
    v,d,k=f['v'],f['diagonal'],f['k']
    if observed_gate is None:a=f['nominal']
    else:
        # Exact mean perturbation of the MLP on the fixed states, before rounding.
        a=observed_gate[:k].T@(f['x'][:k]@v)/k
    t=target/np.linalg.norm(target)
    U=down*(a*np.sqrt(d))
    mu=.2*np.einsum('ij,ij->',U,U)/U.shape[0]+EPS
    if gradient:
        z,n,error=cg(U,t,mu)
    else:
        H=U@U.T
        z=U.T@np.linalg.solve(H+mu*np.eye(len(t)),t)
        n=0
        error=float(np.linalg.norm(U.T@(t-U@z)-mu*z)/np.linalg.norm(U.T@t))
    u=z*np.sqrt(d)
    value=(down@(a*u))@t
    if value<=1e-8:
        u=a*(down.T@t)
        value=(down@(a*u))@t
    u*=f['scale']/max(value,1e-8)
    assert np.isfinite(u).all()
    return u,v,dict(iterations=n,relative_gradient=error,ridge=float(mu),
                    surrogate=float(t@(down@(a*u))),target=float(f['scale']))

def propose(h,norm,gate,up,down,target,x,activations,arm):
    stamp=clock()
    if arm=='random':
        rng=np.random.default_rng(7241073)
        u=rng.normal(size=up.shape[0])
        v=rng.normal(size=up.shape[1])
        u/=np.linalg.norm(u)
        v/=np.linalg.norm(v)
        meta={}
    else:
        assert arm in ['toolkit','aligned','gradient']
        observed=arm!='toolkit'
        f=feature(h,norm,gate,up,x if observed else None)
        u,v,meta=write(f,down,target,activations if observed else None,arm=='gradient')
    return u,v,dict(meta,solve_ms=(clock()-stamp)/1e6)
