"""Frozen task weights, features and separate single-pass reference heads. No optimizers."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase_core import design
from slot_core import unpack

def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-14)

def contrast(x):
    return unit(x-x.mean(axis=-1,keepdims=True))

def silhouettes():
    # Front view centered at x=0. Shoes point to the left in image coordinates.
    y,x=np.indices((28,28),dtype=float)
    z=abs(x-13.5)
    def box(l,r,t,b):
        return (x>=l)&(x<=r)&(y>=t)&(y<=b)
    def span(lo,hi,top,bot):
        return (z>=lo)&(z<=hi)&(y>=top)&(y<=bot)
    def body(half,top,bot):
        return span(0,half,top,bot)
    collar=body(3,0,3)
    shoulders=body(6+.95*np.maximum(y-1,0),1,6)&body(11,1,6)
    short=span(6,10.5+.24*(y-4),4,10)
    arms=span(7+.08*y,10+.115*y,4,24)
    tee=((shoulders|short|body(7.2,4,25))&~collar)
    pants=(body(7,1,9)|((np.abs(z-(3.4+.045*y))<=3.55-.055*y)&(y>=6)&(y<=26)))
    sweater=(body(7,3,24)|shoulders|arms)&~body(2,0,1)
    dress=((body(5,2,11)|span(4,8,2,7)|body(4+.36*(y-10),10,25))&~collar)
    coat=(body(7+.04*y,3,26)|shoulders|arms)&~body(.6,1,26)
    sandal=(box(1,19,19,21)|box(21,25,17,22)|box(22,26,12,18)|
            ((x>=2)&(x<21)&(y>=18-.24*x)&(y<=21-.24*x))|
            ((abs(x-5-.55*(18-y))<1.5)&(y>=12)&(y<=19))|box(17,21,10,16))
    shirt=(shoulders|body(6,4,24)|span(7.5,11.5,4,21))&~body(.65*(7-y),1,7)
    sneaker=box(1,26,17,21)|box(14,25,12,19)|((x>=2)&(x<=17)&(y>=18-.43*x)&(y<=20))
    handle=((x-13.5)/6.5)**2+((y-10)/8.5)**2
    bag=box(2,25,9,24)|((handle>.56)&(handle<=1)&(y<=11))
    boot=box(1,25,18,22)|box(15,25,5,21)|((x>=2)&(x<16)&(y>=21-.52*x)&(y<=22))
    values=np.stack([tee,pants,sweater,dress,coat,sandal,shirt,sneaker,bag,boot]).astype(float)
    values[4,:,13:15]*=.3
    values[6,:,13:15]*=.7
    values[7,20:22]*=.55
    values[9,21:23]*=.6
    basis,_=design('image')
    return contrast((values.reshape(10,-1)@basis.T)@basis)

def image_scores(x):
    return contrast(x)@silhouettes().T

# Approximate duration in frames, early hiss, late hiss, middle, end brightness,
# and relative energy at the center. Never learned from examples.
PHONES=np.array([
    [55,.37,.03,.16,.08,.46],
    [36,.01,.01,.15,.05,.85],
    [34,.28,.01,.08,.05,.75],
    [37,.25,.01,.12,.18,.62],
    [41,.16,.02,.11,.07,.73],
    [47,.19,.16,.22,.15,.77],
    [44,.58,.59,.18,.22,.62],
    [56,.53,.01,.17,.08,.37],
    [33,.00,.29,.18,.16,.66],
    [46,.01,.01,.22,.08,.88]],dtype=np.float64)
PRECISION=np.array([1/11.,3.4,3.4,7.,6.,.9])

def audio_features(state,phones=PHONES,precision=PRECISION):
    k,a=unpack(state)
    assert k.shape==a.shape
    energy=np.square(a)
    env=np.abs(a)
    frame=np.arange(64)
    span=env>=.04*np.maximum(env.max(axis=1)[:,None],1e-14)
    start=np.argmax(span,axis=1)
    end=64-np.argmax(span[:,::-1],axis=1)
    duration=np.where(span.any(1),end-start,0)
    rel=(frame[None,:]-start[:,None]+.5)/np.maximum(duration[:,None],1)
    active=(rel>=0)&(rel<1)&span
    zones=[(rel<.24)&active,(rel>=.24)&(rel<.76)&active,(rel>=.76)&active]
    def feature(v,z,w):
        return (v*z*w).sum(1)/np.maximum((z*w).sum(1),1e-14)
    onset,core,tail=zones
    hiss=k>=24
    low=np.minimum(k,38)/38.
    key=np.stack([duration,feature(hiss,onset,np.sqrt(env)),feature(hiss,tail,np.sqrt(env)),
                 feature(low,core,env),feature(low,tail,env),
                 feature(env,core,span)/np.maximum(env.max(1),1e-14)],axis=1)
    dist=((key[:,None,:]-phones[None,:,:])*precision)**2
    scores=-dist.sum(2)
    # Normalized power over time and frequency, insensitive to global gain.
    edges=[0,2,4,6,8,11,15,20,27,36,48,64]
    bands=[((k>=l)&(k<r)).astype(float) for l,r in zip(edges,edges[1:])]
    parts=[]
    for count in (1,3,6):
        arr=[]
        for j in range(count):
            membership=(rel>=j/count)&(rel<(j+1)/count)
            for band in bands:arr.append((band*membership*env).sum(1))
        parts.append(unit(np.sqrt(np.stack(arr,axis=1))))
    return scores,unit(np.hstack([*parts,.7*unit(key*precision)]))

def raw_summary(kind,x):
    if kind=='image':return contrast(x)
    s=x.reshape(-1,64,64)
    return unit(np.abs(np.fft.rfft(s,axis=2)).reshape(len(s),-1)**.5)

def empirical(features,truth):
    y=np.eye(10)[truth]
    return unit(y.T@features/np.maximum(y.sum(0)[:,None],1))

def one_solve(x,truth):
    y=np.eye(10)[truth]
    # Solve in the sample dimension if the representation is wider.
    alpha=.1*np.square(x).sum()/x.shape[1]
    if x.shape[1]<=len(x):
        return np.linalg.solve(x.T@x+alpha*np.eye(x.shape[1]),x.T@y).T
    return (x.T@np.linalg.solve(x@x.T+alpha*np.eye(len(x)),y)).T
