"""The first three and last five bits are separate groups with canonical byte padding."""
import numpy as np

from ..gradient_bounds.codec import rank,refined
from ..model import check


def packet(x,bits):
    check(bits in (3,5) and x.ndim==2 and x.shape[1]==5 and x.dtype==np.uint8,"packet")
    check(np.all(x<(1<<bits)),"range")
    words = x.astype(np.uint32)@(np.uint32(1)<<(np.arange(5,dtype=np.uint32)*bits))
    return words.astype("<u2" if bits==3 else "<u4").tobytes()


def unpack(raw,n,bits):
    check(bits in (3,5) and len(raw)==n*(2 if bits==3 else 4),"size")
    words = np.frombuffer(raw,"<u2" if bits==3 else "<u4").astype(np.uint32)
    check(np.all(words<(1<<(5*bits))),"padding")
    return ((words[:,None]>>(np.arange(5)*bits))&((1<<bits)-1)).astype(np.uint8)


def ranks(x,center,half):
    return np.frombuffer(rank(x,center,half),np.uint8).reshape(x.shape)


def high(raw,center,half):
    q = unpack(raw,len(center),3)
    radius = half/8
    return center+(2*q.astype(np.int64)-7)*radius,radius,q


def merge(top,raw):
    check(top.ndim==2 and top.shape[1]==5 and top.dtype==np.uint8 and np.all(top<=7),"top")
    return (top<<5)|unpack(raw,len(top),5)


def low(raw,center,half,top):
    return refined(merge(top,raw).tobytes(),center,half)
