"""Read geometry from the ready coordinates of two earlier affine readouts."""
import hashlib
from pathlib import Path
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from pen_cell import PenHead,encode


def check(ok):
    if not ok:
        raise ValueError("invalid optical transfer")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ready(t,old):
    # Absolute position coordinate in the positive (or negative) half.
    y=.825-.6*t
    h=(.625+.5*y)*np.exp(-2*y)
    rate=.5+h
    return old*np.exp(-2*rate)-np.expm1(-2*rate)*(.5/rate)


def recover(h):
    check(h.w.shape==(810,192) and h.arm=="paired")
    center=(h.w*.5).reshape(-1,8,24)
    goal=center[:,:,8:10]
    old=np.ones((len(center),2))
    neg=old.copy()
    points=[]
    clipped=0
    for i in range(8):
        def f(t):
            return 2*(ready(-t,neg)-ready(t,old))
        y=goal[:,i]
        lo=-np.ones_like(y)
        hi=-lo
        check((f(lo)<f(hi)).all())
        clipped+=int(np.sum((y<f(lo)-1e-12)|(y>f(hi)+1e-12)))
        for _ in range(49):
            mid=(lo+hi)*.5
            left=f(mid)<y
            lo,hi=np.where(left,mid,lo),np.where(left,hi,mid)
        t=(lo+hi)*.5
        points.append(t)
        old=ready(t,old)
        neg=ready(-t,neg)
    xy=np.stack(points,1)
    err=encode(xy,"paired")-center.reshape(len(center),192)
    return xy,dict(clipped=clipped,max_abs=float(abs(err).max()),rms=float(np.mean(err**2)**.5),
                   source=h.digest())


def rasterize(xy,labels):
    # This is a numeric feature transform, never a rendering of a target example.
    pts=np.repeat(xy,2,axis=0).copy()
    ids=np.repeat(labels,2)
    widths=np.where((ids==1)[:,None],[[1.1,2.8]],[[3.,4.6]])[np.arange(len(ids)),np.arange(len(ids))%2]
    # Center using equal weights per trajectory point. Keep slope and direction.
    pts-=pts.mean(1,keepdims=True)
    pts[:,:,0]*=.5*widths[:,None]
    pts[:,:,1]*=-3.3
    u=(np.arange(32)+.5)/4-4
    xx,yy=np.meshgrid(u,u)
    grid=np.stack([xx,yy],-1).reshape(1,-1,2)
    out=[]
    for block in np.array_split(pts,27):
        d=np.full((len(block),1024),np.inf)
        for i in range(7):
            a=block[:,i:i+1]
            v=block[:,i+1:i+2]-a
            rel=grid-a
            t=np.clip((rel*v).sum(2)/np.maximum((v*v).sum(2),1e-13),0,1)
            d=np.minimum(d,((rel-t[:,:,None]*v)**2).sum(2))
        out.append((d<=(1.35/2)**2).reshape(-1,8,4,8,4).sum((2,4)))
    return np.concatenate(out),ids
