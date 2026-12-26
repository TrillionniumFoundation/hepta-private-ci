"""Recover positive semidefinite rank-one terms using only already-received payloads."""
from dataclasses import dataclass

import numpy as np

from ..direct_line.wire import GRAD,INIT,PART,TOTAL,Ledger,enclosure,value,width
from ..direct_pcg.certificate import M
from ..direct_shards.wire import COUNT,N
from ..model import check


PRIMARY = "secant"
METHODS = ("diagonal","full_half","secant","sign_flip","omit_ridge")


class Recorded(Ledger):
    def __init__(self,plan):
        super().__init__(plan)
        self.setup = {}
        self.observed = {}

    def transfer(self,op,node,raw,seq=0):
        received = super().transfer(op,node,raw,seq)
        if op in (PART,TOTAL,INIT):
            check((op,node) not in self.setup,"duplicate initialization")
            self.setup[op,node] = received
        if op==GRAD:
            self.observed[node] = (seq,received)
        return received

    def current(self,seq):
        check(len(self.observed)==7 and all(t==seq for t,v in self.observed.values()),"fresh gradients")
        return tuple(self.observed[k][1] for k in range(1,8))


@dataclass(frozen=True)
class Observation:
    penalty: float
    beta: np.ndarray
    diagonal: np.ndarray


def decode(packets):
    values = []
    for node in range(1,8):
        n = COUNT.unpack(packets[PART,node])[0]
        total = COUNT.unpack(packets[TOTAL,node])[0]
        check(0<n<total,"row fraction")
        raw = packets[INIT,node]
        k = width(8)
        beta = value(raw[:k],8).astype(float)
        diagonal = value(raw[k:],8).astype(float)
        check(min(diagonal)>=0,"negative diagonal")
        values.append(Observation(4.*n/total,beta,diagonal))
    return values


def estimate(owner,x,payload,node,seq,name):
    g,_ = enclosure(payload,8)
    gradient = np.array([v/M for v in g])
    s = x.astype(float)-owner.beta
    y = gradient.copy() if name=="omit_ridge" else gradient+owner.penalty*owner.beta
    curvature = float(s@y)
    check(np.isfinite(curvature),"curvature")
    if curvature>0:
        raw = y/np.sqrt(curvature)
        check(np.isfinite(raw).all(),"secant term")
    else:
        raw = np.zeros(N)
    cap = np.sqrt(owner.diagonal)
    w = np.clip(raw,-cap,cap)
    count = int(np.count_nonzero(raw!=w))
    if name=="sign_flip":
        rng = np.random.default_rng(489513+8*seq+node)
        w *= rng.choice((-1.,1.),size=N)
    return w,gradient,s,y,curvature,count


def metric(base,decoded,x,packets,seq,name):
    terms = np.stack([estimate(o,x,g,i,seq,name)[0]
                      for i,(o,g) in enumerate(zip(decoded,packets,strict=True),1)])
    result = terms.T@terms
    result.flat[::N+1] = 0.
    result *= .5
    result += base
    check(np.array_equal(np.diag(result),np.diag(base)),"same diagonal")
    return result
