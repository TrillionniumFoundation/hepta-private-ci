"""Exact binary-plan margin under historical class mixture shifts.
No class labels are made available to a policy. Conditions concern fixed laws.
"""
from functools import lru_cache
from fractions import Fraction as Q
from itertools import combinations
from roster_gate import check,terminal,DECAY,FEE,greater

def gridtest():
    num=0
    for n in range(1,16):
        for a in range(n+1):
            for b in range(n+1):
                x,y=terminal(Q(a,n)),terminal(Q(b,n))
                for t in [Q(-1),Q(-1,3),Q(0),Q(1,3),Q(1),FEE/DECAY**8]:
                    out=greater(a,b,n,t)
                    if x[0]-y[1]>t:check(out,'greater false negative')
                    elif x[1]-y[0]<=t:check(not out,'greater false positive')
                    else:
                        # Exact equality when the two variance terms cancel.
                        check(a*(n-a)==b*(n-b) and Q(a-b,n)==t and not out,'boundary')
                    num+=1
    return num

def slight_risk_counter():
    out=[]
    t=Q(10878,100000)
    for a,b in [(804,700),(1000,900),(902,800)]:
        x,y=terminal(Q(a,1000),Q(1,5)),terminal(Q(b,1000),Q(1,5))
        out.append((x[0]-y[1],x[1]-y[0]))
    check(out[2][1]<t<min(out[0][0],out[1][0]),'mixture counterexample')
    return dict(beta=Q(1,5),threshold=t,gaps=out)

def audioshift(r):
    """All 10 classes have equal mass at radius zero."""
    n=3000; scale=10**8
    check(r['counts']==[n]*10 and r['n']==10*n,'not audio')
    T=FEE/DECAY**8
    u,v=r['new'],r['old']
    count=0
    @lru_cache(None)
    def extrema(tick):
        nonlocal count
        h=scale//10
        m,rem=divmod(tick,h)
        base=sum(u)*h; anchor=sum(v)*h
        for i in range(10):
            others=tuple(j for j in range(10) if j!=i)
            for donors in combinations(others,m):
                a=base+tick*u[i]-h*sum(u[j] for j in donors)
                b=anchor+tick*v[i]-h*sum(v[j] for j in donors)
                for j in others if rem else (None,):
                    if j in donors:continue
                    count+=1
                    x,y=(a-rem*u[j],b-rem*v[j]) if rem else (a,b)
                    if not greater(x,y,n*scale,T):
                        return dict(receiver=i,full_donors=donors,partial_donor=j,
                                    partial_mass=Q(rem,scale),pa=Q(x,n*scale),pb=Q(y,n*scale))
        return None
    lo=0; hi=9*scale//10
    if extrema(lo) is not None:
        return dict(safe_at_origin=False,checked=count)
    if extrema(hi) is None:
        return dict(safe_all=True,checked=count)
    while lo+1<hi:
        mid=(lo+hi)//2
        if extrema(mid) is None:lo=mid
        else:hi=mid
    witness=extrema(hi)
    check(extrema(lo) is None and witness is not None,'TV boundary')
    return dict(safe_through=Q(lo,scale),failure_at=Q(hi,scale),witness=witness,checked=count)

def study(raw):
    return dict(audio={key:audioshift(r) for key,r in raw.items() if key.startswith('audio/')},
                comparator_checks=gridtest(),weak_beta=slight_risk_counter())
