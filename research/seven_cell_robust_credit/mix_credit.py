"""Exact delayed reweighting, signed reference, clipping and a per-lane bound."""
import ctypes
from fractions import Fraction as F
from itertools import product
from math import log

from coupled_int import Q, W, nearest
from evaluate import require, MAX
from replay import digest, same

PIN="e9bd0889a21197e9148624ce7ca8ee40cee318d0bc9c5fd349810799e9710d35"
K=23
R=4*W
DEN=128*W*W
INIT=DEN//K
RADII=(8*Q,2*Q,Q//2,Q//8,Q//32)
MODES=("weighted","equal","leader")


def exact(w,m,y,p):
    return (w*(DEN+(m-y)*(m-p))+DEN-1)//DEN


class Update:
    def __init__(self,path):
        same(digest(path),PIN,"mix kernel")
        self.lib=ctypes.CDLL(str(path.resolve()))
        self.fn=self.lib.mix_credit
        self.fn.argtypes=[ctypes.c_uint64]*4
        self.fn.restype=ctypes.c_uint64
        self.calls=0

    def __call__(self,w,m,y,p):
        out=self.fn(w,m+R,y+R,p+R)
        same(out,exact(w,m,y,p),"weight")
        self.calls+=1
        return out

    def check(self):
        values=(0,1,R-1,R,R+1,2*R-1,2*R,2*R+1,MAX)
        cases=0
        for w in (0,1,INIT,DEN,2*DEN-1,2*DEN,MAX):
            for m,y,p in product(values,repeat=3):
                expected=exact(w,m,y,p) if max(m,y,p)<=2*R and 0<w<2*DEN else MAX
                same(self.fn(w,m,y,p),expected,"ABI")
                cases+=1
        return cases


def quantize(delta,radius):
    return max(-R,min(R,nearest(delta*R,radius)))


def decode(x,origin,radius):
    return max(-4*Q,min(4*Q,origin+nearest(x*radius,R)))


def mean(values,weights):
    n=sum(x*w for x,w in zip(values,weights,strict=True))
    return nearest(n,sum(weights))


class Lane:
    def __init__(self):
        self.w=[INIT]*K
        self.loss=[0]*K
        self.inside=[0]*K
        self.own=0
        self.visits=0
        self.pending=None

    def answer(self,t,u,raw,r):
        require(self.pending is None and len(raw)==K,"slot occupied")
        values=[quantize(v-u,r) for v in raw]
        pred=mean(values,self.w)
        fixed=nearest(sum(values),K)
        leader=min(range(K),key=self.loss.__getitem__)
        self.pending=(t,u,values,pred)
        return [decode(x,u,r) for x in (pred,fixed,values[leader])]

    def close(self,t,delay,y,r,update):
        origin,u,values,pred=self.pending
        same(t-origin,delay,"arrival")
        self.pending=None
        target=quantize(y-u,r)
        self.own+=(pred-target)**2
        for i,v in enumerate(values):
            self.inside[i]+=(v-target)**2
            self.loss[i]+=(decode(v,u,r)-y)**2
            self.w[i]=update(self.w[i],pred,target,v)
        self.visits+=1
        require(self.visits<=4096 and min(self.w)>=1 and sum(self.w)<2*DEN,"mass envelope")

    def audit(self):
        require(self.pending is None,"missing arrival")
        n=self.visits
        bound=128*(log((K*INIT+n*K)/INIT)+n*log(1+1/(8*R)))
        # 1/(8*R) = 1/131072 for Q12 and |m-y| <= 8.
        excess=(self.own-min(self.inside))/(2*W*W)
        require(excess<=bound+1e-9,"per-chain regret")
        return [n,sum(self.w),max(self.w),excess,bound]


def series(seq,forecasts,delay,r,step):
    require(r in RADII and len(seq)==len(forecasts) and len(seq)>delay>0,"segment")
    lanes=[Lane() for _ in range(delay)]
    outputs=[]
    losses=[0]*len(MODES)
    clipped=0
    for t,u in enumerate(seq):
        lane=lanes[t%delay]
        if t>=delay:
            lane.close(t,delay,u,r,step)
            for i,out in enumerate(outputs[t-delay]):
                losses[i]+=(out-u)**2
            clipped+=int(abs(u-seq[t-delay])>r)
        if t+delay<len(seq):
            outputs.append(lane.answer(t,u,forecasts[t],r))
    n=len(seq)-delay
    require(sum(l.visits for l in lanes)==n,"labels")
    scale=4*n*Q*Q
    online=[F(v,scale) for v in losses]
    fixed=[F(sum(l.loss[k] for l in lanes),scale) for k in range(K)]
    return online,fixed,dict(rows=n,targets_outside=clipped,lanes=[l.audit() for l in lanes]),outputs
