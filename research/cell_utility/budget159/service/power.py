"""Outward binomial probabilities. SciPy proposes sample sizes but does not certify them."""
from fractions import Fraction as F
from functools import lru_cache
import json
from .support import check,LEVELS,FULL,terms

ALPHA=F(1,2000)
TARGET=F(19,20)
UNIT=1<<144
DISPLAY=10**21


def check_count(n,p,k):
    check(type(n) is int and type(k) is int and 1<=n<=10**10 and 0<=k<=n)
    check(type(p) is F and 0<p<1)


@lru_cache(maxsize=4096)
def tails(n,p,k):
    """Bounds for Pr(X>k) and Pr(X=k) by ratios on each side of a mode."""
    check_count(n,p,k)
    a,b=p.numerator,p.denominator-p.numerator
    mode=(n+1)*a//(a+b)
    lower=upper=UNIT
    t0=t1=UNIT*int(mode>k)
    m0=m1=UNIT*int(mode==k)
    for direction in (-1,1):
        low=high=UNIT
        j=mode
        while (j>0 if direction<0 else j<n):
            if direction<0:
                x,y=j*b,(n-j+1)*a
            else:
                x,y=(n-j)*a,(j+1)*b
            check(0<x<=y)
            low=low*x//y
            high=(high*x+y-1)//y
            j+=direction
            lower+=low
            upper+=high
            if j>k:
                t0+=low
                t1+=high
            if j==k:
                m0,m1=low,high
            if high<=2**16:
                remaining=j if direction<0 else n-j
                upper+=remaining*high
                if direction>0 or j>k:
                    t1+=remaining*high
                if (k-j)*direction>0:
                    m1=high
                break
    def normalize(x,y):
        return F(x,upper),min(F(1),F(y,lower))
    return normalize(t0,t1),normalize(m0,m1)


def rounded(pair):
    lo,hi=pair
    check(0<=lo<=hi<=1)
    return [lo*DISPLAY//1,-((-hi*DISPLAY)//1)]


def boundary(n,q,k,alpha=ALPHA,p=FULL):
    check(0<q<p<1 and 0<alpha<1)
    (t,u),(a,b)=tails(n,q,k)
    check(u<alpha<t+a and a>0,"proposal does not bracket the exact level")
    coin=((alpha-u)/b,(alpha-t)/a)
    (v,w),(c,d)=tails(n,p,k)
    power=(v+c*coin[0],min(F(1),w+d*coin[1]))
    return power,dict(n=n,threshold=k+1,size=rounded((t,u)),equal=rounded((a,b)),
                      coin=rounded(coin),deterministic_power=rounded((v,w)),
                      optimum=rounded(power))


def propose(n,q,alpha):
    from scipy.stats import binom
    k=int(binom.isf(float(alpha),n,float(q)))
    coin=(float(alpha)-binom.sf(k,n,float(q)))/binom.pmf(k,n,float(q))
    power=binom.sf(k,n,float(FULL))+coin*binom.pmf(k,n,float(FULL))
    return k,power


def propose_size(q,alpha):
    lo,hi=1,4096
    while propose(hi,q,alpha)[1]<float(TARGET):
        lo,hi=hi,2*hi
        check(hi<10**10)
    while hi>lo+1:
        j=(lo+hi)//2
        if propose(j,q,alpha)[1]<float(TARGET):
            lo=j
        else:
            hi=j
    return hi


def crossing(q,alpha):
    n=propose_size(q,alpha)
    def evaluate(j):
        k=propose(j,q,alpha)[0]
        return boundary(j,q,k,alpha)
    for _ in range(128):
        power,b=evaluate(n)
        if power[1]<TARGET:
            n+=1
            continue
        prior,a=evaluate(n-1)
        if prior[0]>=TARGET:
            n-=1
            continue
        check(prior[1]<TARGET<=power[0],"precision")
        return dict(alpha=str(alpha),first=n,before=a,at=b)
    raise ValueError("proposal too far from crossing")


def verify(result):
    check(result["denominator"]==DISPLAY and result["power"]==str(TARGET))
    check(len(result["rows"])==2*len(LEVELS))
    for i,row in enumerate(result["rows"]):
        level=LEVELS[i//2]
        name=("breakeven","pointwise")[i%2]
        q=terms(level)[name]
        check(row["q"]==str(q) and row["requirement"]==name and row["level"]==str(level))
        for k,alpha in (("known",ALPHA*2),("either",ALPHA)):
            r=row[k]
            check(r["alpha"]==str(alpha))
            for j,key in enumerate(("at","before")):
                z=r[key]
                power,evidence=boundary(r["first"]-j,q,z["threshold"]-1,alpha)
                check(evidence==z and (power[0]>=TARGET if not j else power[1]<TARGET))
        check([v["n"] for v in row["fixed"]]==[4096,8192,16384,32768,65536])
        for z in row["fixed"]:
            check(z==boundary(z["n"],q,z["threshold"]-1)[1])
    return True


def analysis():
    result=dict(denominator=DISPLAY,power=str(TARGET),rows=[])
    for level in LEVELS:
        for name in ("breakeven","pointwise"):
            q=terms(level)[name]
            fixed=[boundary(n,q,propose(n,q,ALPHA)[0])[1] for n in
                   (4096,8192,16384,32768,65536)]
            row=dict(q=str(q),level=str(level),requirement=name,
                     known=crossing(q,ALPHA*2),either=crossing(q,ALPHA),fixed=fixed)
            result["rows"].append(row)
    check(verify(result))
    return result


if __name__=="__main__":
    print(json.dumps(analysis(),sort_keys=True,indent=2))
