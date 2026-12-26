"""Synchronous residual message. Sender state is the original vector and echoed center."""
import numpy as np

from .....model import check
from ...codecs import share_decode,share_encode


def first(values,powers):
    n = values.shape[1]
    centers = np.empty_like(values)
    centers[0] = values[0]
    half = np.empty((8,n,1))
    half[0] = 0.
    size = 0
    for k in range(1,8):
        raw = share_encode(values[k],powers[k])
        centers[k],half[k] = share_decode(raw,powers[k],n)
        size += len(raw)
    return centers,half,size


def encode(x,y,r,bits):
    check(bits in (3,8) and x.shape==y.shape==(len(x),5) and r.shape==(len(x),1)
          and np.all(r>0),"local cell")
    residual = x-y
    check(np.isfinite(residual).all() and np.all(np.abs(residual)<=r+1.e-12),"outside cell")
    outside = int(np.count_nonzero(np.abs(residual)>r))
    width = 1<<bits
    rank = np.floor((residual/r+1)*(width/2))
    codes = np.clip(rank,0,width-1).astype(np.uint8)
    if bits==8:
        return codes.tobytes(),outside
    word = codes@(1<<(3*np.arange(5)))
    return word.astype("<u2").tobytes(),outside


def decode(raw,y,r,bits):
    n = len(y)
    check(bits in (3,8) and len(raw)==n*((bits*5+7)//8),"size")
    if bits==8:
        codes = np.frombuffer(raw,np.uint8).reshape(n,5).astype(np.int64)
    else:
        word = np.frombuffer(raw,"<u2").astype(np.int64)
        check((word<32768).all(),"padding")
        codes = (word[:,None]>>(3*np.arange(5)))&7
    width = 1<<bits
    radius = r/width
    return y+(2*codes+1-width)*radius,radius


def refine(values,centers,half,mask,bits):
    n = int(mask.sum())
    request = bytes([1])*n
    responses = clips = 0
    for k in range(1,8):
        y,r = centers[k,mask],half[k,mask]
        check(len(request)==n and request.count(1)==n,"request")
        msg,outside = encode(values[k,mask],y,r,bits)
        centers[k,mask],half[k,mask] = decode(msg,y,r,bits)
        responses += len(msg)
        clips += outside
    return len(request)*7,responses,clips
