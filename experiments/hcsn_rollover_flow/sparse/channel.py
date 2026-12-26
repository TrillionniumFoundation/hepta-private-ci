"""Shared closed-loop packet encoder and independent decoder."""
import numpy as np
from flow.kernel import terms,flow,CENTER,DT,EPS
from sender.codec import quantize,restore,GAIN,SCALES
from .packet import pack,unpack,T,D

MODES=('hx','leak','poly','hx_delta','leak_delta','dpcm')


def settings(x,mode,bits,k):
    kind=mode.removesuffix('_delta')
    diff=k*np.diff(x,axis=1)
    z=diff*DT if kind=='dpcm' else flow(diff,kind,GAIN)[0]
    signal=z-np.pad(z[:,:-1],((0,0),(1,0),(0,0))) if mode.endswith('_delta') else z
    base=np.maximum(signal.std((0,1)),1.e-7)
    spans=[];cost=[]
    for scale in SCALES:
        w=np.minimum(4.,scale*base)
        err=restore(quantize(signal,w,bits),w,bits)-signal
        spans.append(w)
        cost.append((err**2).mean((0,1)))
    return np.stack(spans)[np.argmin(cost,axis=0),np.arange(D)]


def init(x,mode):
    kind=mode.removesuffix('_delta')
    state=np.zeros_like(x)
    h=terms(state,kind,GAIN)[1] if kind!='dpcm' else 0.
    return state,h


def predict(s,h,mode):
    if mode=='dpcm':
        return 0.,0.
    K,r,*_=terms(s,mode.removesuffix('_delta'),GAIN)
    return s+DT*(-K*s-r+h),h+DT*EPS*(r-h)


def select(gain,limit):
    order=np.argsort(-gain,axis=1,kind='stable')[:,:limit]
    act=np.zeros_like(gain,dtype=bool)
    rows=np.arange(len(gain))[:,None]
    act[rows,order]=(gain[rows,order]>0)
    return act


def encode(x,mode,k,w,budget,priority,cross=False,policy=None):
    limit,bits,_=budget
    current=x[:,0].copy()
    s,h=init(current,mode)
    masks=[];digits=[];hist=[]
    for t in range(1,T+1):
        p,h=predict(s,h,mode)
        u=k*(x[:,t]-current)
        z=p+DT*u
        anchor=s if mode.endswith('_delta')else 0.
        q=quantize(z-anchor,w,bits)
        d=anchor+restore(q,w,bits)
        gain=priority*(u**2-((d-z)/DT)**2)
        if cross=='bilateral':
            old=np.sign(s)*(abs(s)>=CENTER)
            new=np.sign(z)*(abs(z)>=CENTER)
            gain*=(old!=new)
        elif cross=='renew':
            gain*=(abs(z-p)>=CENTER)
        elif cross:
            assert cross is True or cross=='cross'
            gain*=((s+CENTER<=0)!=(z+CENTER<=0))
        active=select(gain,limit) if policy is None else policy(gain,limit)
        assert (active.sum(1)<=limit).all()
        s=np.where(active,d,p)
        current=current+(s-p)/(DT*k)
        masks.append(active)
        digits.append(q)
        hist.append(current)
    return np.stack(masks,1),np.stack(digits,1),np.stack(hist,1)


def decode(buf,mode,k,w,budget):
    current,masks,digits=unpack(buf,budget)
    s,h=init(current,mode)
    hist=[current]
    bits=budget[1]
    for t in range(T):
        p,h=predict(s,h,mode)
        d=restore(digits[:,t],w,bits)
        if mode.endswith('_delta'):
            d+=s
        s=np.where(masks[:,t],d,p)
        current=current+(s-p)/(DT*k)
        hist.append(current)
    return np.stack(hist,1),masks,digits


def transmit(x,mode,k,w,budget,priority,cross=False,policy=None):
    m,v,hist=encode(x,mode,k,w,budget,priority,cross,policy)
    buf=pack(x[:,0],m,v,budget)
    decoded,active,q=decode(buf,mode,k,w,budget)
    assert np.array_equal(m,active) and np.array_equal(v[m],q[m])
    err=float(np.max(abs(decoded[:,1:]-hist)))
    assert err<1.e-10 and np.array_equal(decoded[:,0],x[:,0])
    return decoded.clip(0.,255.),m,buf.shape[1],err
