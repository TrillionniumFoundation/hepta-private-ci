"""Exact finite-support total variation lower envelope. No confidence intervals inferred."""
from fractions import Fraction as F
from functools import lru_cache
from collections import Counter
from dataclasses import dataclass
import numpy as np
EPS=F(1,2048)
RADII=(F(0),EPS,F(1,128),F(1))
def need(ok):
    if not ok:raise ValueError('risk contract violation')

def hist(z):
    a=np.bincount(z+5,minlength=11)
    return tuple((i-5,int(c)) for i,c in enumerate(a) if c)

@lru_cache(maxsize=8192)
def lower(counts,radius):
    """Pairs (integer value, count), increasing order and strictly positive counts."""
    need(counts and type(radius)==F and 0<=radius<=1)
    n=sum(c for _,c in counts)
    low=counts[0][0]
    left=n*radius
    s=F(sum(v*c for v,c in counts))
    for v,c in reversed(counts[1:]):
        take=min(left,c)
        s-=take*(v-low)
        left-=take
        if not left:break
    return s/n

def witness(counts,radius):
    need(tuple(sorted(counts))==counts)
    lo=counts[0][0]
    n=sum(k for _,k in counts)
    before={v:F(k,n) for v,k in counts}
    after=before.copy()
    moved=F(0)
    for v,_ in reversed(counts[1:]):
        w=min(radius-moved,after[v])
        if not w:break
        after[v]-=w
        after[lo]+=w
        moved+=w
    need(min(after.values())>=0 and sum(after.values())==1)
    need(sum(abs(after[v]-before[v]) for v in after)/2==moved<=radius)
    value=sum(v*w for v,w in after.items())
    need(value==lower(counts,radius))
    return dict(mass={str(v):str(t) for v,t in after.items()},used=str(moved),lower=str(value))

@lru_cache(maxsize=2048)
def critical(counts):
    # Largest admissible radius for nonnegative expectation, or None if infeasible even at zero.
    n=sum(c for _,c in counts)
    s=sum(v*c for v,c in counts)
    low=counts[0][0]
    if s<0:return None
    if low>=0:return F(1)
    moved=0
    for v,c in reversed(counts[1:]):
        if s<=(v-low)*c:
            radius=(moved+F(s,v-low))/n
            need(lower(counts,radius)==0)
            return radius
        s-=(v-low)*c
        moved+=c
    raise ValueError('missing crossing')
def summary(counts):
    r=critical(counts)
    return dict(change=dict(counts),critical=None if r is None else str(r),
             lower={str(a):str(lower(counts,a)) for a in RADII})

@dataclass(frozen=True)
class Delta:
    score:tuple
    right:tuple
    fewer_wrong:tuple
    def utility(self,width):return lower(self.score,width)
    def permits(self,mode):
        if mode=='pooled':return True
        if mode=='nominal':return self.utility(F(0))>=0
        if mode=='point':return self.score[0][0]>=0
        need(mode in ('primary','legacy','all_robust'))
        w=EPS if mode=='all_robust' else F(0)
        return self.utility(EPS)>=0 and lower(self.right,w)>=0 and lower(self.fewer_wrong,w)>=0

def delta(a,b):
    need(a.shape==b.shape and a.dtype==b.dtype==np.int8 and a.size)
    return Delta(hist(b-a),hist((b==1).astype('i1')-(a==1)),hist((a==-4).astype('i1')-(b==-4)))
def describe(a,b,full=False):
    d=delta(a,b)
    change=summary(d.score)
    change.update(lost_correct=int(((a==1)&(b!=1)).sum()),gained_correct=int(((a!=1)&(b==1)).sum()),
                  new_wrong=int(((a!=-4)&(b==-4)).sum()),removed_wrong=int(((a==-4)&(b!=-4)).sum()),
                  nominal_total=int((b-a).sum()))
    if full:
        change.update(right=summary(d.right),fewer_wrong=summary(d.fewer_wrong),
                      witness=witness(d.score,F(1,128)))
    return change
def contamination(counts,maxcost):
    before=lower(counts,F(0))
    if before<0:return None
    if not maxcost:return '1'
    return str(before/(maxcost+before))
