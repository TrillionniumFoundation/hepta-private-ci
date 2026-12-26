"""A fixed 32-bit shared exponent frame and signed second-layer derivative interval."""
import numpy as np

from ..model import check,sigmoid
from ..reduction.range.decision.verifier import interval,request_mask,widen


def allocation(p):
    gain = (np.abs(p["u"])@np.abs(p["r"]))
    width = np.full(5,5,np.int64)
    width[np.argsort(-gain,kind="stable")[:2]] += 1
    return width


def layout(width):
    check(width.shape==(5,) and (width==6).sum()==2 and np.isin(width,(5,6)).all(),"layout")
    limit = (1<<(width-1))-1
    offset = width.cumsum()-width+5
    return limit,offset,(1<<width)-1


def send(x,scale,width):
    check(x.ndim==2 and x.shape[1]==5 and len(x)>0 and np.isfinite(x).all(),"local")
    levels,offset,mask = layout(width)
    peak = np.abs(x).max(axis=1)
    check(np.all(peak<=scale),"range")
    mantissa,exponent = np.frexp(peak)
    ceiling = exponent-(mantissa==.5)
    shift = np.where(peak==0,31,np.minimum(31,int(np.log2(scale))-ceiling)).astype(np.int64)
    check(np.all((shift>=0)&(shift<=31)),"shift")
    step = np.ldexp(scale,-shift)[:,None]/levels
    q = np.rint(x/step).astype(np.int64)
    check(np.all(np.abs(q)<=levels),"overflow")
    frame = shift | (((q&mask)<<offset).sum(axis=1))
    return frame.astype("<u4").tobytes()


def receive(raw,scale,n,width):
    check(n>0 and len(raw)==4*n,"size")
    levels,offset,mask = layout(width)
    frame = np.frombuffer(raw,"<u4").astype(np.int64)
    shift = frame&31
    unsigned = (frame[:,None]>>offset)&mask
    signed = (unsigned+levels+1)%(mask+1)-levels-1
    check(np.all(np.abs(signed)<=levels),"reserved")
    check(np.all((shift==31)|np.any(np.abs(signed)>levels//2,axis=1)),"noncanonical exponent")
    half = np.ldexp(scale,-shift)[:,None]/(2*levels)
    return signed*(2*half),half


def rank(x,center,half):
    scaled = (x-center)/half
    check(np.isfinite(scaled).all() and np.all(np.abs(scaled)<=1+1e-12),"rank")
    return np.clip(np.floor((scaled+1)*128),0,255).astype(np.uint8).tobytes()


def refined(raw,center,half):
    check(len(raw)==center.size and center.shape==half.shape,"residual")
    code = np.frombuffer(raw,np.uint8).reshape(center.shape).astype(np.int64)
    return center+(2*code-255)*(half/256),half/256


def signed_interval(total,radius,p):
    # Bound logit variation from the midpoint of the first activation box.
    left,right = widen(total-radius+p["b"],total+radius+p["b"])
    lower,upper = widen(np.tanh(left),np.tanh(right))
    a = .5*(upper+lower)
    d = .5*(upper-lower)
    u,r = p["u"],p["r"]
    z = a@u+p["c"]
    dz = d@np.abs(u)
    zlo,zhi = widen(z-dz,z+dz)
    far = np.maximum(np.abs(zlo),np.abs(zhi))
    near = np.maximum(np.maximum(zlo,-zhi),0.)
    lo,hi = widen(1.-np.tanh(far)**2,1.-np.tanh(near)**2)
    signed = u*r
    center = ((hi+lo)*.5)@signed.T
    spread = ((hi-lo)*.5)@np.abs(signed).T
    delta = np.sum(d*(np.abs(center)+spread),axis=1)
    base = np.tanh(z)@r+p["o"]
    l,h = widen(base-delta,base+delta)
    return widen(sigmoid(l),sigmoid(h))


def enclosure(total,radius,p,tight):
    lo,hi = interval(total,radius,p)
    if tight:
        pending = request_mask(lo,hi)
        if pending.any():
            low,high = signed_interval(total[pending],radius[pending],p)
            lo[pending] = np.maximum(lo[pending],low)
            hi[pending] = np.minimum(hi[pending],high)
    return lo,hi


def accepted(total,radius,p,tight):
    lo,hi = enclosure(total,radius,p,tight)
    return request_mask(lo,hi),lo>.5
