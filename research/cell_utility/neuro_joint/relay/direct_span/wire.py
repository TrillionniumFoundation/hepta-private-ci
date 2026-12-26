"""Fixed-rate triangular moments and actual coefficient packets."""
import numpy as np

from ..direct_line.wire import BOUND,wire_plan
from ..model import check
from ..transport.frames import HEADER
from .basis import NAMES


STATS,COEFF,UPPER,DECISION = range(60,64)


def payload(d):
    check(0<=d<=65,"width")
    return d*(d+3)+8*(d+2)


def cost(d):
    setup = wire_plan(8,8,False,0)["setup"]
    return setup+7*(4*HEADER.size+payload(d)+4*(d+1)+BOUND.size+1)


def largest(cap):
    return max((d for d in range(66) if cost(d)<=cap),default=-1)


def configurations(tight,old):
    widths = {"fixed":26,"tight":largest(tight),"old":largest(old)}
    variants = {"scale":("history",0),"affine":("history",1)}
    for d in sorted(set(widths.values())):
        if d>=2:
            variants.update({f"{name}_{d}":(name,d) for name in NAMES})
    return widths,variants


def pack(g,h):
    d = len(h)-1
    check(g.shape==(d+1,d+1) and np.isfinite(g).all() and np.isfinite(h).all(),"moments")
    head = np.r_[g[np.triu_indices(d)],h[:d]]
    tail = np.r_[g[:,-1],h[-1]]
    check(head.size==0 or max(abs(head))<=np.finfo(np.float16).max,"range")
    return head.astype("<f2").tobytes()+tail.astype("<f8").tobytes()


def unpack(raw,d):
    check(len(raw)==payload(d),"length")
    tri = np.triu_indices(d)
    k = len(tri[0])
    head = np.frombuffer(raw,"<f2",count=k+d).astype(float)
    tail = np.frombuffer(raw,"<f8",offset=2*(k+d))
    check(np.isfinite(head).all() and np.isfinite(tail).all(),"moments")
    g = np.empty((d+1,d+1))
    g[tri] = g[tri[::-1]] = head[:k]
    g[:,-1] = g[-1,:] = tail[:-1]
    return g,np.r_[head[k:],tail[-1]]
