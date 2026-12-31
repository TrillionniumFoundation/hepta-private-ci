"""Anytime paired diagnostics for a fixed comparison. Integer-safe log thresholds."""
from fractions import Fraction as F
from functools import lru_cache
from math import floor
S=10**9
FAMILY=32*4
ALPHA=F(1,20)
@lru_cache(None)
def loglo(x):
    # log(x)=2 atanh((x-1)/(x+1)); enclose the discarded tail.
    if x<=0:raise ValueError('positive ratio')
    x=F(x)
    if x<F(1,2):return loglo(2*x)+loglo(F(1,2))
    if x>2:return loglo(x/2)+loglo(F(2))
    w=(x-1)/(x+1)
    k=40
    v=sum(2*w**i/i for i in range(1,2*k,2))
    if w<0:v-=2*abs(w)**(2*k+1)/((2*k+1)*(1-w*w))
    return floor(v*S)
P=F(1,1000)
# One-sided processes for nonpositive net, nonnegative net,
# excessive conditional damage and acceptable conditional damage.
UP=tuple(F(i,100)for i in (4,20,60,90))
LOW=tuple(P*F(i,100)for i in (10,40,70,90))
HIGH=tuple(P*F(i,100)for i in (110,140,200,400))
def table():
    signs=[(loglo(1+x),loglo(1-x))for x in UP]
    rates=lambda alts:[(loglo(u/P),loglo((1-u)/(1-P)))for u in alts]
    return dict(gain=signs,loss=signs,low_damage=rates(LOW),high_damage=rates(HIGH))
TABLE=table()
BOUND=-loglo(ALPHA/(4*FAMILY))
class Watch:
    def __init__(self):
        self.n=self.pos=self.neg=self.keep=0
        self.first={}
    def add(self,n,gain,damage,prev):
        if not (0<=damage<=prev<=n and 0<=gain<=n-prev and all(type(x)is int for x in (n,gain,damage,prev))):
            raise ValueError('paired counts')
        self.n+=n;self.pos+=gain;self.neg+=damage;self.keep+=prev-damage
        for key,values in TABLE.items():
            p,q=(self.pos,self.neg)if key=='gain'else (self.neg,self.pos)if key=='loss'else (self.neg,self.keep)
            if key not in self.first and max(a*p+b*q for a,b in values)>=BOUND:
                self.first[key]=self.n
    def decision(self):
        if 'loss'in self.first or 'high_damage'in self.first:return 'hold_back'
        if 'gain'in self.first and 'low_damage'in self.first:return 'supported'
        return 'insufficient'
