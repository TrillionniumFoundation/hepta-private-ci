"""Finite sequential decision channels with an explicit budget for errors."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import comb,prod
from collections import defaultdict
from typing import NamedTuple
import sys

from dispatch_risk import INPUT
from massive_panel import body,digest,require
from risk_input import inputs,sequence,ORDER
from feedback_reliability import statistics

P=F(1,20)
MAX_D,MAX_N,SERVICES=120,6000,10
FAILURE=F(1,20)
CAPS=(9,11,13,15,17)
THRESHOLDS=range(1,8)


class Rule(NamedTuple):
    positive: int
    negative: int
    cap: int

    def decision(self,i,score):
        if score>=self.positive:
            return True
        if score<=-self.negative:
            return False
        if i==self.cap:
            return score>0
        return None

    def poll(self,answer):
        score=0
        for i in range(1,self.cap+1):
            bit=answer()
            require(type(bit) is bool,'a missing answer is not a no')
            score+=1 if bit else -1
            stop=self.decision(i,score)
            if stop is not None:
                return stop,i
        raise ValueError('invalid channel')


@lru_cache(None)
def walk(rule,q):
    # Active paths at one time have equal denominators. Use integer masses.
    denom=1
    active={0:1}
    yes=no=work=0
    for i in range(1,rule.cap+1):
        work+=sum(active.values())
        d=q.denominator
        denom*=d
        work*=d
        yes*=d
        no*=d
        next_state=defaultdict(int)
        for score,m in active.items():
            for delta,weight in ((1,q.numerator),(-1,d-q.numerator)):
                out=rule.decision(i,score+delta)
                if out is None:
                    next_state[score+delta]+=m*weight
                elif out:
                    yes+=m*weight
                else:
                    no+=m*weight
        require(yes+no+sum(next_state.values())==denom,'mass')
        active=next_state
    require(not active,'terminal')
    return F(yes,denom),F(work,denom)


def choose():
    olds=[Rule(t,t,c) for t,c in product(THRESHOLDS,CAPS)]
    news=[Rule(a,b,c) for a,b,c in product(THRESHOLDS,THRESHOLDS,CAPS)]
    count=0
    best=None
    for old in olds:
        e,work=walk(old,P)
        require(walk(old,1-P)==(1-e,work),'symmetry')
        for new in news:
            f,no=walk(new,P)
            positive,yes=walk(new,1-P)
            risk=MAX_D*e+MAX_N*f+SERVICES*(1-positive)
            if risk>FAILURE:
                continue
            count+=1
            bound=MAX_D*work+MAX_N*no+SERVICES*yes/positive
            row=bound,risk,old,new
            if best is None or row<best:
                best=row
    require(best is not None,'no feasible certificate')
    cost,risk,old,new=best
    return old,new,dict(examined=len(olds)*len(news),feasible=count,risk=str(risk),
                        expected_bound=str(cost),old=old,new=new)


@lru_cache(None)
def cdf(n,m,p):
    return sum((comb(n,i)*p**i*(1-p)**(n-i) for i in range(m+1)),F(0))


def geom(z,n):
    return F(n) if z==1 else (1-z**n)/(1-z)


def extrema(info,old,new,p=P):
    k,m,events,disputed=info
    e,co=walk(old,p)
    f,cn=walk(new,p)
    t,cy=walk(new,1-p)
    A,B=cdf(k,m-1,e),cdf(k,m,e)
    h,w=events.count(0),events.count(1)
    x=len(events)-h-w
    survive=1-f
    g=1-t
    miss=g**h
    # Truth classes are ordered by their qualification value, not score.
    low=survive**x*(A+survive**w*(1-miss)*(B-A))
    high=(1-miss)*B+miss*A*(1-survive**w*(1-survive**x))
    require(0<=low<=high<=1,'qualification extrema')
    positives=cy*geom(g,h)
    negatives=cn*geom(survive,w+x)
    endpoints=[disputed*co+positives+miss*negatives,
               disputed*co+negatives+survive**(w+x)*positives]
    return low,high,min(endpoints),max(endpoints)


def natural(info,old,new,p=P):
    k,m,events,disputed=info
    e,co=walk(old,p)
    f,cn=walk(new,p)
    t,cy=walk(new,1-p)
    A,B=cdf(k,m-1,e),cdf(k,m,e)
    # Compose successive affine stopping steps backwards.
    score,cost=A,F(0)
    for z in reversed(events):
        stop,unit,r=(t,cy,B) if z==0 else (f,cn,A if z==1 else F(0))
        score=stop*r+(1-stop)*score
        cost=unit+(1-stop)*cost
    return score,disputed*co+cost


def describe(infos,old,new):
    pmin,pmax,cmin,cmax=zip(*(extrema(info,old,new) for info in infos),strict=True)
    p,c=zip(*(natural(info,old,new) for info in infos),strict=True)
    need=[prod(pmin),prod(p),prod(pmax)]
    cost=[sum(cmin),sum(c),sum(cmax)]
    require(sorted(need)==need and sorted(cost)==cost,'extrema')
    return dict(ppm=[int(q*10**6) for q in need],
                millicalls=[int(v*1000) for v in cost])


def run(*args):
    old,new,settings=choose()
    settings.update(error=str(P),max_disputes=MAX_D,max_proposals=MAX_N,services=SERVICES,
                    union_target=str(FAILURE))
    table={}
    methods={'sequential':(old,new)}
    for n in (1,5,9,11,13):
        methods['fixed_'+str(n)]=(Rule(n,n,n),)*2
    for p,groups,labels,history in inputs(*args):
        require(digest(groups)==INPUT[p],'frozen offers')
        infos=[statistics(g,y,sequence(p,g,ORDER[0])) for g,y in zip(groups,labels,strict=True)]
        d=sum(info[3] for info in infos)
        n=sum(len(info[2]) for info in infos)
        require(d<=MAX_D and n<=MAX_N and len(infos)==SERVICES,'scope')
        require(all(m>0 or 0 in z for k,m,z,r in infos),'not even feasible with perfect answers')
        observed={k:describe(infos,*pair) for k,pair in methods.items()}
        require(observed['sequential']['ppm'][0]>=950000,'conditional guarantee')
        table[p]=dict(disputes=d,proposals=n,methods=observed)
    return dict(settings=settings,inputs=INPUT,panels=table)


if __name__=='__main__':
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b'\n')
