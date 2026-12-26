"""Exact optimization of the terminal-only decision class on a frozen finite panel."""
from collections import defaultdict
from fractions import Fraction as F
from bisect import bisect_left

LABELS = (0,4,5)


def need(ok,msg="invalid terminal comparison"):
    if not ok:
        raise ValueError(msg)


def values(c,p,eta):
    need(0<=p<=1 and 0<=c<=2 and -1<=eta<=3)
    def u(x):
        return x-5*max(x*0,-x-eta)
    return (u(-c),p*u(-1-c)+(1-p)*u(1-c),p*u(1-c)+(1-p)*u(-1-c))


def action(c,p,eta):
    x = c-eta
    scale = 2+5*(max(x+1,0)-max(x-1,0))
    bias = 5*max(1-abs(x),0)
    a = (2*p-1)*scale
    return 4 if a < -bias else 5 if a > bias else 0


def optimize(rows,calls):
    # rows are (reach mass, fee, probability of positive outcome). Terminal choices
    # cannot change reach probabilities. Calls include all original continuations.
    need(len(rows)>0 and sum(m for m,_,_ in rows)==1 and 1<=calls<=7)
    need(all(isinstance(v,(F,int)) for row in rows for v in row))
    support = sorted({F(c+j) for _,c,_ in rows for j in (-1,0,1)})
    base = [F(0)]*(len(support)+1)
    slope = base.copy()
    for mass,c,p in rows:
        need(mass>0 and 0<=c<=2 and 0<=p<=1)
        # On each interval, choose the better affine function between STOP
        # and the more likely side. Locate the switch among global support values.
        for lo,hi in [(-1,c-1),(c-1,c),(c,c+1),(c+1,3)]:
            if lo==hi:
                continue
            left,right = bisect_left(support,lo),bisect_left(support,hi)
            if hi==3:
                right = len(support)
            if left==right:
                continue
            a,b = values(c,p,F(lo)),values(c,p,F(hi))
            side = 2 if p>=F(1,2) else 1
            dl,dr = a[side]-a[0],b[side]-b[0]
            def add(start,end,index):
                if start==end:
                    return
                m = mass*(b[index]-a[index])/(hi-lo)
                h = mass*a[index]-lo*m
                base[start] += h
                base[end] -= h
                slope[start] += m
                slope[end] -= m
            if min(dl,dr)>=0:
                add(left,right,side)
            elif max(dl,dr)<=0:
                add(left,right,0)
            else:
                split = F(lo)+(hi-lo)*dl/(dl-dr)
                mid = bisect_left(support,split,left,right)
                add(left,mid,side if dl>0 else 0)
                add(mid,right,side if dr>0 else 0)
    m,h = F(-1,4),-F(calls,100)
    obj,chosen = None,None
    for i,t in enumerate(support):
        m += slope[i]
        h += base[i]
        v = h+t*m
        if obj is None or v>obj:
            obj,chosen = v,t
    brute = sum(q*max(values(c,p,chosen)) for q,c,p in rows)-chosen/4-F(calls,100)
    need(obj==brute,"support sweep differs")
    return chosen,obj,len(support)


def histogram(rows,labels):
    need(len(labels)==len(rows))
    result = defaultdict(F)
    for (mass,c,p),k in zip(rows,labels,strict=True):
        need(k in LABELS)
        if k==0:
            result[-c] += mass
        else:
            q = p if k==5 else 1-p
            result[1-c] += mass*q
            result[-1-c] += mass*(1-q)
    return {v:q for v,q in result.items() if q}


def score(dist,calls):
    need(sum(dist.values())==1 and all(q>0 for q in dist.values()))
    mean = sum(r*m for r,m in dist.items())
    left = F(1,20)
    total = F()
    for r,m in sorted(dist.items()):
        take = min(left,m)
        total -= r*take
        left -= take
        if not left:
            break
    return mean-5*total-F(calls,100)
