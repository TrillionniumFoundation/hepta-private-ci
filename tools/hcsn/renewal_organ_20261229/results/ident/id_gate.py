"""Two simultaneous anytime confidence certificates. Input: only counts from the selected streams."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import accumulate
from math import log,expm1,isqrt
Q=1<<14
Y=tuple(F(x,4) for x in (-6,-4,-2,-1,0))
EPS=F(1,32)
def check(z,name):
    if not z:raise ValueError(name)
def norm(c):
    n=sum(c)
    if not n:return None
    return tuple(F(x,n) for x in c)
def roots(x):
    D=10**20
    u=isqrt((x.numerator*D*D)//x.denominator)
    return F(u,D),F(u+1,D)
def inner(p,values=Y,h=F(1),fee=F(0)):
    mu=sum(t*x for t,x in zip(p,values))
    u=sum(t*x*x for t,x in zip(p,values))
    lo,hi=roots(1+(u-mu*mu)/h)
    return (mu-h*(fee+F(2,3)*(hi-1)),mu-h*(fee+F(2,3)*(lo-1)))
def gap(left,right,fee=EPS):
    b=inner(left)
    a=inner(right,fee=fee)
    return (a[0]-b[1],a[1]-b[0])

@lru_cache(None)
def radius(n):
    if not n:return F(1)
    k=n.bit_length()-1
    # Natural log upper bound, alpha=1/40, two arms, 30 nonempty proper subsets.
    d=(40*2*30*(k+1)*(k+2)-1).bit_length()
    L=F(7*d,10)
    mid=F(3*(1<<k),2)
    scale=(8*L*Q*Q)/mid
    eta=F(isqrt(scale.numerator//scale.denominator)+1,Q)
    return min(F(1),eta/8+L/(eta*n))

ODDS=(1,2,4,8,16,32)
KAPPA=40*2*4*2*len(ODDS)
LOGS=[(d,log(1+1/d)) for d in ODDS]
@lru_cache(None)
def lower(x,n):
    if not n or not x:return F(0)
    # Floats only select one of six *predeclared* test martingales and suggest a grid point.
    v,d=max((d*expm1((x*L-log(KAPPA))/n),d) for d,L in LOGS)
    k=min(Q-1,int(Q*v))
    if k<=0:return F(0)
    # Certify LR((k/Q)) >= KAPPA exactly. LR is decreasing in the tested probability.
    top=(pow(d+1,x) << (14*n + (d.bit_length()-1)*(n-x)))
    for _ in range(3):
        if k>0 and top>=KAPPA*pow(d*Q+k,n):return F(k,Q)
        k-=1
    return F(0)

def bands(c,style):
    check(len(c)==5 and all(type(x) is int and x>=0 for x in c),'counts')
    n=sum(c)
    if n==0:return (F(0),)*4,(F(1),)*4
    low=[];high=[]
    for count in list(accumulate(c))[:-1]:
        if style=='tv':
            lo=max(F(0),F(count,n)-radius(n))
            hi=min(F(1),F(count,n)+radius(n))
        elif style=='cut':
            lo=lower(count,n)
            hi=1-lower(n-count,n)
        else:raise ValueError(style)
        low.append(lo);high.append(hi)
    return tuple(low),tuple(high)

def mass(cdf):
    prev=F(0)
    p=[]
    for x in (*cdf,F(1)):
        check(prev<=x<=1,'cdf')
        p.append(x-prev)
        prev=x
    return tuple(p)

def bounds(band,drift=F(0)):
    low,high=band
    # Raise the lower CDF pointwise through prefix maxima; vice versa for the upper.
    lows=list(accumulate([max(0,v-drift) for v in low],max))
    highs=list(accumulate([min(1,v+drift) for v in reversed(high)],min))[::-1]
    if any(a>b for a,b in zip(lows,highs)):return None
    return mass(highs),mass(lows)  # low-value distribution first

def approve(pair,fee=EPS):
    x,y=pair
    if x is None or y is None:return False
    return gap(x[1],y[0],fee)[0]>0

def decide(old,new):
    pm=norm(old),norm(new)
    ready=all(pm)
    rules=dict(plug=bool(ready and gap(*pm,F(0))[0]>0),charged=bool(ready and gap(*pm)[0]>0))
    evidence={}
    for style in ('tv','cut'):
        evidence[style]=[bands(c,style) for c in (old,new)]
        rules[style]=approve([bounds(b) for b in evidence[style]])
    rules['either']=rules['tv'] or rules['cut']
    rules['drift']=any(approve([bounds(b,EPS) for b in evidence[style]]) for style in evidence)
    return rules,evidence
