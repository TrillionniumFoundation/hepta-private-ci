"""Smooth budget relaxation with exact VJP through all time steps and the budget."""
import numpy as np
from scipy.special import expit,softmax
from flow.kernel import DT,EPS,terms
from sender.codec import GAIN

TAU=.012
TQ=.35


def gate(g,limit,tau=TAU):
    # limit zero-logit null slots allow fewer than limit active signals.
    lo=np.minimum(g.min(1),0.)-40.*tau
    hi=np.maximum(g.max(1),0.)+40.*tau
    for _ in range(47):
        mid=(lo+hi)/2.
        total=expit((g-mid[:,None])/tau).sum(1)+limit*expit(-mid/tau)
        lo,hi=np.where(total>=limit,mid,lo),np.where(total<limit,mid,hi)
    lam=((lo+hi)/2.)[:,None]
    a=expit((g-lam)/tau)
    blank=expit(-lam/tau)
    err=float(np.max(np.abs(a.sum(1,keepdims=True)+limit*blank-limit)))
    assert err<1e-7
    v=a*(1-a)/tau
    den=v.sum(1,keepdims=True)+limit*blank*(1-blank)/tau
    return a,v,np.maximum(den,1e-30),err


def smooth_quantize(z,w,bits,temp=TQ):
    step=2.*w/(1<<bits)
    nodes=(np.arange(1<<bits)+.5)*step[:,None]-w[:,None]
    delta=(z[:,:,None]-nodes)/step[None,:,None]
    pi=softmax(-delta**2/temp,axis=2)
    d=np.sum(pi*nodes,axis=2)
    var=np.sum(pi*(nodes-d[:,:,None])**2,axis=2)
    deriv=2.*var/(temp*step**2)
    return d,deriv


def dynamics(s,h,q,mode,r0):
    if mode=='dpcm':
        return np.zeros_like(s),h,(0.,0.,0.,0.,0.,1.)
    size=np.exp(q)
    b=s*size
    K,r,Kx,rx=terms(b,mode,GAIN)
    f=(r-r0)/size
    p=s+DT*(-K*s-f+h)
    hn=h+DT*EPS*(f-h)
    ds=1.-DT*(K+b*Kx+rx)
    dq=-DT*(Kx*b*s+rx*s-f)
    return p,hn,(ds,DT,dq,DT*EPS*rx,1-DT*EPS,DT*EPS*(rx*s-f))


def run(X,mode,par,base,budget,omega,grad=False,tau=TAU,temp=TQ):
    """X is k0*(frame_t-frame_0); estimator and state are in normalized units."""
    theta,t,q=par
    limit,bits,_=budget
    w=base*np.exp(t)
    priority=np.exp(theta)
    x=np.zeros_like(X[:,0])
    s=x.copy();h=x.copy()
    r0=terms(s,mode,GAIN)[1] if mode!='dpcm'else 0.
    cache=[];pred=[];event=[];check=0.
    for j in range(X.shape[1]):
        p,h,dyn=dynamics(s,h,q,mode,r0)
        u=X[:,j]-x
        z=p+DT*u
        d,dz=smooth_quantize(z,w,bits,temp)
        g=priority*(u*u-((d-z)/DT)**2)
        a,v,den,err=gate(g,limit,tau)
        check=max(check,err)
        s=p+a*(d-p)
        x=x+a*(d-p)/DT
        event.append(a.sum(1))
        pred.append(x)
        if grad:
            cache.append((a,v,den,p,u,z,d,dz,g,dyn))
    pred=np.stack(pred,axis=1)
    residual=pred-X
    loss=np.mean(omega*residual**2)
    if not grad:
        return loss,pred,float(np.mean(event)),check
    gx=0.;gs=0.;gh=0.
    out=np.zeros_like(par)
    delta=2.*omega*residual/residual.size
    for j in reversed(range(X.shape[1])):
        a,v,den,p,u,z,d,dz,g,dyn=cache[j]
        gx=gx+delta[:,j]
        dual=gs+gx/DT
        ga=dual*(d-p)
        gp=(1-a)*dual-gx/DT
        gd=a*dual
        gg=v*(ga-(v*ga).sum(1,keepdims=True)/den)
        out[0]+=np.sum(gg*g,axis=0)
        b=gg*priority
        gu=2.*u*b
        gz=2.*(d-z)*b/DT**2
        gd=gd-gz
        out[1]+=np.sum(gd*(d-z*dz),axis=0)
        gz=gz+gd*dz
        gp=gp+gz
        gx=gx-(gu+DT*gz)
        ps,ph,pq,hs,hh,hq=dyn
        out[2]+=np.sum(gp*pq+gh*hq,axis=0)
        gs,gh=gp*ps+gh*hs,gp*ph+gh*hh
    return loss,out,float(np.mean(event)),check
