"""Post-hoc attainable lower envelopes on the frozen empirical distribution. No model export."""
from collections import Counter
from functools import lru_cache
from fractions import Fraction
from math import lcm,comb
from offline import rc,need,frozen

U=rc.UNIT
R=1<<24
ENC=("fp32","q24")
MODES=("free","zero_added_empirical","never_cancel","fixed")
COST=(1,5)


def active(value,c):
    return 2*value<U if c==1 else 6*value<=5*U


def support(encoding):
    if encoding=="fp32":
        return 0x3f800000
    need(encoding=="q24","encoding")
    return R


@lru_cache(None)
def val(code,fmt):
    return rc.units(code,fmt=="q24")


def ceiling(fmt,c):
    if c==1:
        return 0x3effffff if fmt=="fp32" else R//2-1
    return 0x3f555555 if fmt=="fp32" else (5*R)//6


def interval(fmt,mask):
    lower,upper=0,support(fmt)
    for c,a in mask:
        end=ceiling(fmt,c)
        need(active(val(end,fmt),c) and not active(val(end+1,fmt),c),"adjacent codes")
        if a:
            upper=min(upper,end)
        else:
            lower=max(lower,end+1)
    need(lower<=upper,"inconsistent decision profile")
    return lower,upper


def nearest(s,n,fmt,mask):
    # Monotone integer search between ordered positive finite bit patterns.
    # Compare squared-loss distances using integers. In a tie take the lower code.
    a,b=interval(fmt,mask)
    lo,hi=a,b
    while lo<hi:
        j=(lo+hi+1)//2
        if n*val(j,fmt)<=s*U:
            lo=j
        else:
            hi=j-1
    dist=lambda j:abs(n*val(j,fmt)-s*U)
    j=min((lo,min(b,lo+1)),key=dist)
    need((j==a or dist(j)<=dist(j-1)) and (j==b or dist(j)<=dist(j+1)),"neighbor certificate")
    return val(j,fmt)


def sign(w,l):
    return Fraction(sum(comb(w+l,k) for k in range(w,w+l+1)),1<<(w+l))


def holm(pvals):
    out={}
    greatest=Fraction()
    for i,key in enumerate(sorted(pvals,key=pvals.get)):
        greatest=max(greatest,min(Fraction(1),(len(pvals)-i)*pvals[key]))
        out[key]=greatest
    return out


class Panel:
    def __init__(self,cohort,book):
        self.rows=cohort
        self.cols=book
        self.m=len(cohort)
        self.t=[sum(row.values()) for row in cohort]
        self.scale=lcm(*self.t)
        self.factor=[self.scale//q for q in self.t]
        self.D=self.scale*self.m
        self.V=self.D*U*U
        self.pos=Counter()
        self.neg=Counter()
        self.total=Counter()
        self.hits=Counter()
        for repo,w in zip(cohort,self.factor,strict=True):
            for (x,y),n in repo.items():
                (self.pos if y else self.neg)[x]+=n*w
                self.total[x]+=n*w
                self.hits[x,y]+=n
        need(sum(self.total.values())==self.D,"mass")
        self.keys=tuple(sorted(self.total))

    def mask(self,x,p,costs,mode):
        cond=[]
        for c in costs:
            alarm=active(p[x],c)
            if (mode=="fixed" or (alarm and (mode=="never_cancel" or
                     (mode=="zero_added_empirical" and self.neg[x]>0)))):
                cond.append((c,alarm))
        return tuple(cond)

    def best(self,p,fmt,costs,mode):
        need(mode in MODES,"policy")
        return {x:nearest(self.pos[x],self.total[x],fmt,self.mask(x,p,costs,mode))
                for x in self.keys}

    def continuous_infimum(self,p,costs,mode):
        value=Fraction()
        for x,n in self.total.items():
            q=Fraction(self.pos[x],n)
            for c,yes in self.mask(x,p,costs,mode):
                t=Fraction(c,1+c)
                q=min(q,t) if yes else max(q,t)
            value+=self.pos[x]*(1-q)**2+self.neg[x]*q*q
        return value/self.D

    def squared(self,q):
        return sum(self.pos[i]*(U-q[i])**2+self.neg[i]*q[i]**2 for i in self.keys)

    def losses(self,q):
        return [w*sum(n*(q[x]-U*y)**2 for (x,y),n in row.items())
                for row,w in zip(self.rows,self.factor,strict=True)]

    def decision(self,q,old,c):
        fee=missed=fp=added=saved=flips=0
        for x in self.keys:
            alarm=active(q[x],c)
            parent=active(old[x],c)
            fees=self.pos[x] if alarm else c*self.neg[x]
            fee+=fees
            if alarm:
                fp+=self.hits[x,1]
                if not parent:
                    saved+=self.hits[x,0]
            else:
                missed+=self.hits[x,0]
                if parent:
                    added+=self.hits[x,0]
            flips+=(alarm!=parent)*(self.hits[x,0]+self.hits[x,1])
        return dict(fee=fee/self.D,fee_exact=str(Fraction(fee,self.D)),fn=missed,fp=fp,
                    added=added,saved=saved,flips=flips),fee

    def attainable_fee(self,p,c,mode,threshold):
        minimum=0
        # Per-cell optimum is separable. Keep parent on ties, then find the minimum
        # number of decision flips by bounded dynamic programming over target counts.
        dp={0:0}
        for x in self.keys:
            old=active(p[x],c)
            allowed=[old] if self.mask(x,p,[c],mode) else (True,False)
            choices=[((self.hits[x,0]+self.hits[x,1])*(old!=take),
                       self.pos[x] if take else c*self.neg[x]) for take in allowed]
            minimum+=min(fee for _,fee in choices)
            after={}
            for moves,base in dp.items():
                for n,fee in choices:
                    k=moves+n
                    after[k]=min(after.get(k,6*self.D),base+fee)
            dp=after
        need(min(dp.values())==minimum,"fee recurrence")
        possible=[k for k,v in dp.items() if v<=threshold]
        return dict(min_fee=minimum/self.D,fee_exact=str(Fraction(minimum,self.D)),
                    min_event_flips_to_match=min(possible) if possible else None,
                    matches=minimum<=threshold)
