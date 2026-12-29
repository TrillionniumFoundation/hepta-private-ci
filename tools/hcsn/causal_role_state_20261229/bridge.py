"""Causal active-row editor. The physical HIA kernel owns both renewal coordinates."""
from pathlib import Path
import sys,math
import numpy as np
from scipy.special import softmax
HERE=Path(__file__).resolve().parent
ONLINE=HERE.parent/'causal_hialex_online_20261229'
STEM=HERE.parent/'causal_stem_20261229'
sys.path.insert(0,str(ONLINE))
from local import Local,ROLES,EXPERTS,FADING,need
sys.path.insert(0,str(STEM))
from stem import Q,law,word
from native import Native

S=16384
ORIGIN=63/64
RHO=FADING
A0=63*Q//64
B0=3*Q//8
BOUND=2.5*S/(Q*(1-RHO))
DIMS=len(ROLES),len(EXPERTS)


def encode(logp):
    """Bounded inverse on the positive barrier branch, never clip log evidence."""
    need(np.isfinite(logp).all() and logp.min()>=-71 and logp.max()<=0,'evidence domain')
    eq=ORIGIN+logp/(S*(1-RHO))
    rate=.5/eq
    dt=-math.log(RHO)/rate
    need(dt.min()>.05 and dt.max()<1,'duration')
    clock=np.log((dt-.05)/(1-dt))
    hit=rate-.5
    lo,hi=np.zeros_like(eq),np.full_like(eq,10.)
    for _ in range(48):
        mid=.5*(lo+hi)
        large=(.625+.5*mid)*np.exp(-2*mid)>hit
        lo,hi=np.where(large,mid,lo),np.where(large,hi,mid)
    coeff=law(.825-.5*(lo+hi),clock)
    need(np.max(abs(coeff[3]-RHO))<2e-15 and
         np.max(abs(coeff[4]-(1-RHO)*eq))<2e-15,'inverse residual')
    q=tuple(word(t) for t in coeff)
    need(np.all(q[3]==int(RHO*Q)),'decay word')
    return q


def decode(a):
    return (a-A0)*(S/Q)


class Circuit:
    """One file, no workspace sharing. The second axis is expert index."""
    def __init__(self,weights,native):
        self.weights=weights
        self.op=native
        self.b=np.full(DIMS,B0,dtype=np.int64)
        self.a=np.full(DIMS,A0,dtype=np.int64)
        self.local=None
        self.pending=None
        self.pos=320
        self.tick=0

    def start(self,prefix,first):
        need(type(prefix)==bytes and len(prefix)==64 and type(first)==int and 0<=first<=255,'window')
        need(self.pos==320 and self.pending is None,'unfinished')
        local=Local(prefix,self.weights)
        local.observe(first)
        self.local=local
        self.pos=0

    def distribution(self):
        need(self.pos<320 and self.pending is None,'order')
        r,p=self.local.experts()
        out=softmax(decode(self.a[r]))@p[0]
        need(out.min()>0 and abs(out.sum()-1)<1e-12,'law')
        self.pending=r,p[0],out
        return out.copy()

    def reveal(self,y):
        need(self.pending is not None and type(y)==int and 0<=y<=255,'outcome')
        r,p,out=self.pending
        q=encode(np.log(p[:,y]))
        b,a=self.op(q,self.b[r],self.a[r],r,self.tick)
        self.b[r],self.a[r]=b,a
        self.local.observe(y)
        self.pos+=1
        self.tick+=1
        self.pending=None
        return -math.log(float(out[y]))
