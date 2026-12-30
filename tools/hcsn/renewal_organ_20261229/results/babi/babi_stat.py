"""Paired, story-cluster sign randomization on exact question totals."""
from collections import Counter, deque
from math import log10

def times(q,w):
    out=[0]*(len(q)+w)
    for i,c in enumerate(q):
        out[i]+=c
        out[i+w]+=c
    return out

def sign_tail(hist,observed):
    # F=prod (1+x^j)^m_j. The lower inclusive tail counts assignments
    # for which sum of weights carrying the minus sign <= (W-|D|)/2.
    # For |D|>0 this tail and the reflected tail are disjoint.
    m=sum(hist.values())
    weight=sum(j*n for j,n in hist.items())
    if not 0<=observed<=weight or (weight-observed)%2:
        raise ValueError("inconsistent observed contrast")
    if not observed:
        return 1<<m,m
    limit=(weight-observed)//2
    # xF'D=NF where D=prod(1+x^j), N=sum j*m_j*x^j*D/(1+x^j)
    den=[1]
    num=[0]
    for w,k in sorted(hist.items()):
        if w<=0 or k<=0:
            raise ValueError("positive weights and frequencies required")
        if w>limit:
            continue
        num=times(num,w)
        for j,v in enumerate(den):
            num[j+w]+=v*k*w
        den=times(den,w)
    lag=deque([1],maxlen=max(1,len(den)-1))
    tail=1
    ds=[(h,num[h]+h*den[h],den[h]) for h in range(1,len(den)) if den[h] or num[h]]
    for i in range(1,limit+1):
        top=sum((b-i*d)*lag[h-1] for h,b,d in ds if h<=i)
        v,r=divmod(top,i)
        if r or v<0:
            raise ArithmeticError("invalid generating-function coefficient")
        tail+=v
        lag.appendleft(v)
    return 2*tail,m

def contrast(cluster_delta):
    hist=Counter(abs(v) for v in cluster_delta.values() if v)
    numerator,m=sign_tail(hist,abs(sum(cluster_delta.values())))
    p=numerator/(1<<m)
    return {"stories":len(cluster_delta),"nonzero":m,
            "improved":sum(v>0 for v in cluster_delta.values()),
            "damaged":sum(v<0 for v in cluster_delta.values()),
            "tied":len(cluster_delta)-m,"abs_delta_hist":dict(hist),
            "p_two_sided":p if p>0 else None,
            "log10_p_two_sided":min(0.0,log10(numerator)-m*log10(2.0))}
