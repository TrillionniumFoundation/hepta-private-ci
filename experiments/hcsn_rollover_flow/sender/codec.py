"""Equal-rate scalar channels for 12x20 AV. No sample labels in the codec."""
import numpy as np
from flow.kernel import flow, inverse, terms, DT, EPS

MODES=('hx','poly','leak','no_call','no_risk','none','pcm','innovation')
RATES=(1,2,4,8)
SCALES=(.25,.5,.75,1.0,1.5,2.,3.,4.,6.,8.)
GAIN=1.5


def quantize(z,span,bits):
    num=2**bits
    u=.5*num*(z/span+1.)
    return np.clip(np.floor(u),0,num-1).astype('u1')


def restore(q,span,bits):
    return ((q.astype(float)+.5)*(2./2**bits)-1.)*span


def pack(start,q,bits):
    mask=np.arange(bits-1,-1,-1,dtype='u1')
    ints=q.reshape(len(q),-1,1)
    seq=((ints>>mask)&1).reshape(len(q),-1)
    out=np.column_stack([start.astype('u1'),np.packbits(seq,axis=1)])
    assert out.shape==(len(q),20+(220*bits+7)//8)
    return out


def unpack(raw,bits):
    x=raw[:,:20].astype(float)
    z=np.unpackbits(raw[:,20:],axis=1,count=220*bits).reshape(len(x),11,20,bits)
    q=(z@2**np.arange(bits-1,-1,-1)).astype('u1')
    return x,q


def open_loop(x,mode,k,center):
    if mode=='pcm':
        return x[:,1:]-center
    d=np.diff(x,axis=1)*k
    return d if mode in ('none','innovation') else flow(d,mode,GAIN)[0]


def recover(start,z,mode,k,center):
    if mode=='pcm':
        y=z+center
    else:
        u=z if mode in ('none','innovation') else inverse(z,mode,GAIN)
        y=start[:,None]+np.cumsum(u/k,axis=1)
    return np.concatenate([start[:,None],y],axis=1).clip(0.,255.)


def closed(x,k,span,bits):
    current=x[:,0].copy()
    code=[]
    for t in range(1,12):
        q=quantize((x[:,t]-current)*k,span,bits)
        current+=restore(q,span,bits)/k
        code.append(q)
    return np.stack(code,axis=1)


def translate(x,k,span,bits):
    """Materialize a predictive HX boundary and invert its decoded readings."""
    s=np.zeros_like(x[:,0])
    h=terms(s,'hx',GAIN)[1]
    codes=[]
    sent=[]
    reco=x[:,0].copy()
    for t in range(1,12):
        K,r,_,_=terms(s,'hx',GAIN)
        p=s+DT*(-K*s-r+h)
        u=(x[:,t]-reco)*k
        exact=p+DT*u
        assert np.max(abs((exact-p)/DT-u))<2.e-13
        # Tie decisions are computed in residual coordinates, before cancellation.
        q=quantize(u,span,bits)
        d=restore(q,span,bits)
        s,h=p+DT*d,h+DT*EPS*(r-h)
        reco+=d/k
        sent.append(s)
        codes.append(q)
    return np.stack(codes,axis=1),np.stack(sent,axis=1)


def roundtrip(x,mode,bits,n,verify=True):
    train=x[:n]
    center=train[:,1:].mean((0,1))
    k=.16/np.maximum(np.diff(train,axis=1).std((0,1)),1.)
    z=open_loop(x,mode,k,center)
    base=np.maximum(z[:n].std((0,1)),1.e-7)
    # Find the best clipping radius by feature, using training reconstruction only.
    spans=[];cost=[]
    for scale in SCALES:
        span=np.minimum(base*scale,4.) if mode not in ('pcm','innovation','none') else base*scale
        code=closed(train,k,span,bits) if mode=='innovation' else quantize(z[:n],span,bits)
        res=recover(train[:,0],restore(code,span,bits),mode,k,center)
        spans.append(span)
        cost.append(((res[:,1:]-train[:,1:])**2).mean((0,1)))
    span=np.stack(spans)[np.argmin(cost,axis=0),np.arange(20)]
    code=closed(x,k,span,bits) if mode=='innovation' else quantize(z,span,bits)
    buf=pack(x[:,0],code,bits)
    start,rx=unpack(buf,bits)
    assert np.array_equal(start,x[:,0]) and np.array_equal(rx,code)
    recon=recover(start,restore(rx,span,bits),mode,k,center)
    check=float(np.max(abs(recover(x[:,0],z,mode,k,center)-x)))
    assert check<1e-10
    if mode=='innovation' and verify:
        exact,sent=translate(x,k,span,bits)
        assert np.array_equal(rx,exact)
        hx=recover(start,sent,'hx',k,center)
        check=max(check,float(np.max(abs(hx-recon))))
        assert check<1e-10
    return recon,dict(bits=bits,mode=mode,bytes=buf.shape[1],check=check),span
