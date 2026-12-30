"""Exact finite-population risk, stopping laws, and pointwise power bounds."""
from fractions import Fraction as F
from math import comb

RISK_DEN = 200


def hyper(m,k,n):
    """Integer hypergeometric masses with common denominator C(m,n)."""
    low=max(0,n-(m-k))
    high=min(k,n)
    value=comb(k,low)*comb(m-k,n-low)
    for s in range(low,high+1):
        yield s,value
        if s<high:
            value=value*(k-s)*(n-s)//((s+1)*(m-k-n+s+1))


def boundaries(m,cut,risk_den=RISK_DEN):
    """For each t, nonpositive for s <= low, positive for s >= high.

    Hypergeometric-prior-ratio confidence set for K. K<=cut means
    nonpositive score. Uses integers, including the crossing comparison.
    """
    if cut<0:
        return [(-1,0)]*(m+1)
    if cut>=m:
        return [(m,m+1)]*(m+1)
    out=[]
    for n in range(m+1):
        den=comb(m,n)
        threshold=den//(risk_den*(n+1))
        high=max(s for s,v in hyper(m,cut,n) if v>threshold)+1
        low=min(s for s,v in hyper(m,cut+1,n) if v>threshold)-1
        assert -1<=low<high<=n+1
        assert high*(m+1)>=(cut+1)*n and low*(m+1)<=(cut+1)*n
        out.append((low,high))
    assert out[-1]==(cut,cut+1)
    return out


def stop(n,s,table):
    low,high=table[n]
    return 1 if s>=high else -1 if s<=low else 0


def confidence(m,n,s,risk_den=RISK_DEN):
    """All counts not excluded at this observation. Empty history is legal."""
    den=comb(m,n)
    valid=[k for k in range(s,m-n+s+1)
           if risk_den*(n+1)*comb(k,s)*comb(m-k,n-s)>den]
    assert valid==list(range(min(valid),max(valid)+1))
    return min(valid),max(valid)


def distribution(m,k,table):
    """Count whole binary sequences reaching either boundary for the first time."""
    assert 0<=k<=m and len(table)==m+1
    plus=[0]*(m+1)
    minus=plus.copy()
    alive=[1]
    for n,(lo,hi) in enumerate(table):
        if n:
            alive=[alive[0]]+[a+b for a,b in zip(alive,alive[1:])]+[alive[-1]]
        for s,ways in enumerate(alive):
            if not ways:
                continue
            if s>k or n-s>m-k:
                alive[s]=0
            elif s<=lo or s>=hi:
                target=plus if s>=hi else minus
                target[n]+=ways*comb(m-n,k-s)
                alive[s]=0
        if not any(alive):
            break
    total=comb(m,k)
    assert sum(plus)+sum(minus)==total
    return plus,minus,total


def quantile(weights,den,q=95):
    s=0
    for t,w in enumerate(weights):
        s+=w
        if s*100>=q*den:
            return t
    return None


def summary(m,k,cut,table):
    plus,minus,total=distribution(m,k,table)
    correct,wrong=(plus,minus) if k>cut else (minus,plus)
    assert RISK_DEN*sum(wrong)<=total
    weights=[a+b for a,b in zip(plus,minus)]
    mean=F(sum(i*v for i,v in enumerate(weights)),total)
    return dict(mean=round(float(mean),4),p50=quantile(weights,total,50),
                p95_correct=quantile(correct,total),wrong_probability=str(F(sum(wrong),total)))


def full_gain_cdf(m,k,cut,table):
    plus,minus,total=distribution(m,k,table)
    out=[]
    running=0
    for num in (plus if k>cut else minus):
        running+=num
        out.append(running)
    return out,total


def same_budget(pool,m,budget,cdf,total):
    n=min(pool,budget)
    mass=sum(w*cdf[s] for s,w in hyper(pool,m,n))
    return F(mass,comb(pool,n)*total)


def most_power(m,k,opponent,n,risk_den=RISK_DEN):
    """Maximum randomized power with n outcomes, under a simple boundary law.

    Flip bits when the true count is smaller, to use a single upper tail.
    """
    if k<opponent:
        k,opponent=m-k,m-opponent
    assert k>opponent
    den=comb(m,n)
    high=max(0,n-(m-opponent))
    acc=0
    for v,w in hyper(m,m-opponent,n):
        pivot=n-v
        if risk_den*(acc+w)>den:
            break
        acc+=w
    else:
        raise AssertionError
    assert pivot>=high
    tail=at=0
    for s,w in hyper(m,k,n):
        if s>pivot:
            tail+=w
        elif s==pivot:
            at=w
    val=F(tail*risk_den*w_at(m,opponent,n,pivot)+(den-risk_den*acc)*at,
          den*risk_den*w_at(m,opponent,n,pivot))
    assert 0<=val<=1
    return val


def w_at(m,k,n,s):
    return comb(k,s)*comb(m-k,n-s)


def optimal_p95(m,k,cut):
    """Ex post lower bound for the 95th percentile of a correct sign decision."""
    if cut<0 or cut>=m:
        return 0
    opponent=cut if k>cut else cut+1
    a,b=-1,m
    while b-a>1:
        mid=(a+b)//2
        if most_power(m,k,opponent,mid)>=F(19,20):
            b=mid
        else:
            a=mid
    assert b>0 and most_power(m,k,opponent,b-1)<F(19,20)<=most_power(m,k,opponent,b)
    return b


def tiny_checks():
    from itertools import combinations
    cases=0
    # A larger risk budget creates early crossings in the tiny enumerations.
    for m in range(1,10):
        for cut in range(m):
            table=boundaries(m,cut,4)
            for n in range(m+1):
                for s in range(n+1):
                    a,b=confidence(m,n,s,4)
                    assert stop(n,s,table)==int(a>cut)-int(b<=cut)
            for k in range(m+1):
                plus,minus,total=distribution(m,k,table)
                plus2=[0]*(m+1)
                minus2=plus2.copy()
                for z in combinations(range(m),k):
                    s=0
                    for n in range(m+1):
                        if n:
                            s+=int(n-1 in z)
                        sign=stop(n,s,table)
                        if sign:
                            (plus2 if sign>0 else minus2)[n]+=1
                            break
                    cases+=1
                assert (plus,minus)==(plus2,minus2)
                assert 4*sum(plus if k<=cut else minus)<=total
                p=F(0)
                for n in range(m+1):
                    power=most_power(m,k,cut if k>cut else cut+1,n,4)
                    assert p<=power
                    assert F(sum((plus if k>cut else minus)[:n+1]),total)<=power
                    p=power
    return cases
