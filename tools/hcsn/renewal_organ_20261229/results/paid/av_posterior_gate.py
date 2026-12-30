"""Posterior query advantage under the stated exogenous law.
All coefficients independent of the test suite. No environment or scorer import.
"""
from pathlib import Path
from fractions import Fraction as F
from math import lcm
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_period_gate import PeriodSelector,g,need,read_mask,multiply,CAP,D

# Fourths of a query, conditional gain intervals for the two change classes.
# Constructed from a full finite population bound, never from an unchosen trial.
RANGES={'truth':(28,68,20,21),'bandit':(24,60,12,13)}
GRID=lcm(1<<D,*(p*(p-1) for p in range(2,D+1)))


def two_runs(r,n,x):
    """Count circular two-run words matching n observed bits, newest stored at bit 0."""
    if n==0:return r*(r-1)
    changes=((x^(x>>1)) & ((1<<(n-1))-1)).bit_count()
    if changes==0:return (r-n)*(r-n+1)//2
    if changes==1:return r-n+1
    return int(changes==2)


def posterior(mask,ones,n,past):
    up=mass=0
    for d in range(2,D+1):
        flag=1<<(d-1)
        if not (mask&flag):continue
        a=min(n,d)
        x=past&((1<<a)-1)
        m=GRID>>a
        u=GRID//(d*(d-1))
        v=m+u*two_runs(d,a,x)
        mass+=v
        if n>=d:
            if ones&flag:up+=v
        else:
            up+=(m>>1)+u*two_runs(d,n+1,(x<<1)|1)
    need(0<=up<=mass and mass>0,'zero posterior support')
    return up,mass


def proposal(prior,up,total,mode):
    lo,hi,far_lo,far_hi=RANGES[mode]
    margin=(far_lo*(total-up)-hi*up) if prior else (lo*up-far_hi*(total-up))
    return int(margin>0),max(0,margin),4*total


class PosteriorSelector(PeriodSelector):
    def __init__(self,parent,mode='bandit',rule='posterior',engine=None):
        need(rule=='posterior','posterior selector identity')
        super().__init__(parent,mode,'period',engine)
        self.rule='posterior'

    def _begin(self):
        mask=read_mask(self._rows)
        ones=multiply(self.engine,self._rows,self.past)
        up,total=posterior(mask,ones,self.age,self.past)
        prior=(self.past&1) if self.age else 1
        active,num,den=proposal(prior,up,total,self.mode)
        if self.misses>=CAP:active=num=0
        arm=prior^active
        # The base finish checks unanimity only when override is set. Soft choices are
        # accounted separately, and a full loss of support is what triggers fallback.
        self.plan=dict(action=arm,prior=prior,forced=int(bool(up)) if up in (0,total) else None,
              override=False,lag_mask=mask,posterior=[up,total],advantage=[num,den])
        self._running=g.launch(self.parent,arm)
        return arm

    def finish(self):
        old=self.misses
        r=super().finish()
        self.misses=min(CAP,old+r['reset'])
        r['override']=r['prior']!=r['action']
        r['wrong']=int(r['override'] and r['action']!=int(r['local']))
        return r
