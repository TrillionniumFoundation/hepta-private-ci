"""Independent exact reverse recurrence, quantile and convex hinge verification."""
import json
from pathlib import Path
from fractions import Fraction as F
from functools import lru_cache
from math import comb
if not __debug__:raise RuntimeError('enable assertions')
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'power').is_dir() else D.parent/'r20'
A=F(1,40)
SCALE=10**8

def outward(v):return [int(v*SCALE//1),int(-((-v*SCALE)//1))]

def binomial(n,p):
    assert n>0 and 0<=p<=1 and type(p) is F
    c,b=p.numerator,p.denominator
    v=[0]*(n+1)
    if c==0:
        v[0]=1
        return v
    v[n]=c**n
    for j in range(n,0,-1):
        v[j-1],r=divmod(v[j]*j*(b-c),(n-j+1)*c)
        assert not r
    assert sum(v)==b**n and sum(j*w for j,w in enumerate(v))==n*c*b**(n-1)
    return v

@lru_cache(None)
def cutoff(n,l,u):
    # The probability of not rejecting is exactly (1-A) at the null endpoint.
    v=binomial(n,l/(l+u))
    budget=sum(v)*(1-A)
    total=0
    for k,y in enumerate(v):
        total+=y
        if total>budget:
            q=(total-budget)/y
            assert 0<q<=1
            return k,q
    raise AssertionError

@lru_cache(None)
def needed(n,l,u):
    @lru_cache(None)
    def raw(k):
        return sum((1-l/2**j)**(n-k)*(1+u/2**j)**k for j in range(1,8))
    target=8/A
    if raw(n)<target:return None
    lo,hi=0,n
    while lo+1<hi:
        k=(lo+hi)//2
        if raw(k)<target:lo=k
        else:hi=k
    assert raw(lo)<target<=raw(hi)
    return lo+(target-raw(lo))/(raw(hi)-raw(lo))

def hinge(v,t):
    # Prefix mass and first moment excluding each integer boundary.
    # The slope of E[(r-B)+]/(r-t) has the sign of E[(B-t) I(B<r)].
    if t is None:return F(0),None
    a=b=0
    sums=[(a,b)]
    for j,w in enumerate(v):
        a+=w
        b+=j*w
        sums.append((a,b))
    def sign(k):
        m,h=sums[k]
        return h*t.denominator-t.numerator*m
    if sign(len(v))<=0:return F(0),None
    lo,hi=int(t)+1,len(v)
    assert sign(lo)<=0 and sign(hi)>0
    while lo+1<hi:
        k=(lo+hi)//2
        if sign(k)<0:lo=k
        else:hi=k
    assert sign(lo)<=0<=sign(lo+1)
    m,h=sums[lo]
    lower=1-F(lo*m-h,a)/(lo-t)
    assert 0<=lower<=1
    return lower,lo

def pair(n,l,u,effect):
    assert 0<=effect<=u and l>0 and u>0
    k,q=cutoff(n,l,u)
    v=binomial(n,(l+effect)/(l+u))
    optimal=(sum(v[k+1:])+q*v[k])/sum(v)
    lower,j=hinge(v,needed(n,l,u))
    assert 0<=lower<=optimal<=1
    return optimal,lower,j

def verify():
    old=json.loads((R/'power/results.json').read_bytes())
    small=json.loads((R/'power/stream.json').read_bytes())
    assert old['scale']==small['scale']==SCALE
    out={}
    for width,l,u in [('original',F(1),F(1)),('half',F(1,2),F(1,2)),('margin',F(1),F(1,2))]:
        for key,r in old['budgets'].items():
            n=int(key)
            k,q=cutoff(n,l,u)
            t=needed(n,l,u)
            required=outward((l+u)*t/n-l) if t is not None else None
            if width=='original':
                assert k==r['k'] and outward(q)==r['tie'] and r['fixed_min_score_mean']==required
                first=r['min_advantage_in_10000']
                for i in (first-1,first):
                    v=binomial(n,(1+F(i,10000))/2)
                    p=(sum(v[k+1:])+q*v[k])/sum(v)
                    assert (p>=F(4,5))==(i==first)
            rec=dict(minimum=required,k=k,tie=outward(q),scenarios={})
            for effect,expected in r['alternatives'].items():
                e=F(effect)
                gap=e*1280
                if width!='original' and gap not in (9,43,92):continue
                p,b,w=pair(n,l,u,e)
                got=dict(optimal=outward(p),fixed_lower=outward(b),hinge=w)
                if width=='original':assert got==expected
                elif width=='half' and n in (40,4096):
                    assert outward(p)==small['paired_gap_support_sensitivity'][f'{n}:{int(gap)}:1/2']
                if width!='original':rec['scenarios'][int(gap)]=got
            if width!='original':out[f'{width}:{n}']=rec
    return dict(scale=SCALE,verified=28,additional=out)

if __name__=='__main__':print(json.dumps(verify(),indent=2,sort_keys=True))
