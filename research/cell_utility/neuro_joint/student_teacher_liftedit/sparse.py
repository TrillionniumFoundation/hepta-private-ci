"""Sparse integer feasibility with rounded elimination and disjoint fallback boxes."""
from collections import Counter
from itertools import combinations
from math import gcd

from . import structure as s

check=s.check


def insert(rows,x,y):
    """For integer variables divide a common factor with an upward-rounded RHS."""
    d=gcd(*x)
    if not d:
        return y<=0
    if d!=1:
        x=tuple(a//d for a in x)
        y=-((-y)//d)
    if x not in rows or y>rows[x]:
        rows[x]=y
    return True


def eliminate(rows):
    """Project the last coordinate. Every integer solution survives."""
    lower=[]
    upper=[]
    out={}
    for x,y in rows.items():
        if x[-1]>0:
            lower.append((x[:-1],y,x[-1]))
        elif x[-1]<0:
            upper.append((x[:-1],y,-x[-1]))
        elif not insert(out,x[:-1],y):
            return None
    check(lower and upper)
    for x,y,a in lower:
        for u,v,b in upper:
            reduction=gcd(a,b)
            p,q=a//reduction,b//reduction
            left=tuple(q*j+p*k for j,k in zip(x,u,strict=True))
            if not insert(out,left,q*y+p*v):
                return None
    return out


def integer(rows,n,stats):
    """If a projected lattice point has no lift, branch across the empty unit gap."""
    if not n:
        check(not rows)
        return ()
    stats["calls"]+=1
    projected=eliminate(rows)
    if projected is None:
        return None
    point=integer(projected,n-1,stats)
    if point is None:
        return None
    lower=[]
    upper=[]
    for vec,rhs in rows.items():
        a=vec[-1]
        if a:
            z=rhs-s.r.dot(vec[:-1],point)
            if a>0:
                lower.append(-((-z)//a))
            else:
                upper.append(z//a)
    lo,hi=max(lower),min(upper)
    if lo<=hi:
        return point+(min(hi,max(lo,0)),)
    check(lo==hi+1)
    stats["split"]+=1
    for sign,bound in ((1,lo),(-1,-hi)):
        cut=(0,)*(n-1)+(sign,)
        check(bound>rows[cut])
        answer=integer({**rows,cut:bound},n,stats)
        if answer is not None:
            return answer
    return None


def search(system,base):
    constraints=s.residual(system,base)
    violations=[set(i for i,t in enumerate(x) if t) for x,y in constraints if y>0]
    active=tuple(i for i in range(s.WIDTH) if any(x[i] for x,_ in constraints))
    stats=Counter(violations=len(violations),eligible=len(active))
    trace=[]

    def subset(indices,limit):
        rows={}
        stats["attempts"]+=1
        for x,y in constraints:
            if not insert(rows,tuple(x[j] for j in indices),y):
                return None
        for pos,j in enumerate(indices):
            axis=tuple(int(k==pos) for k in range(len(indices)))
            value=base[j]
            insert(rows,axis,max(-limit,-s.BOUND-value))
            insert(rows,tuple(-u for u in axis),max(-limit,value-s.BOUND))
        witness=integer(rows,len(indices),stats)
        if witness is not None:
            patch=dict(zip(indices,witness,strict=True))
            check(s.validate(system,s.changed(base,patch)))
            return patch
        return None

    for size in range(len(active)+1):
        tested=0
        accepts=[]
        for idx in combinations(active,size):
            tested+=1
            if any(v.isdisjoint(idx) for v in violations):
                continue
            result=subset(idx,2*s.BOUND)
            if result is not None:
                accepts.append((idx,result))
        trace.append(dict(size=size,supports=tested,viable=len(accepts)))
        if accepts:
            break
    else:
        raise ArithmeticError("empty bounded weight class")
    # One global monotone feasibility test across every minimally supported patch.
    best=min(accepts,key=lambda pair:max(map(abs,pair[1].values()),default=0))[1]
    high=max(map(abs,best.values()),default=0)
    low=-1
    while low+1<high:
        mid=(high+low)//2
        for idx,_ in accepts:
            probe=subset(idx,mid)
            if probe is not None:
                high=mid
                best=probe
                break
        else:
            low=mid
    check(all(best.values()) and high==max(map(abs,best.values()),default=0))
    if high:
        check(all(subset(idx,high-1) is None for idx,_ in accepts))
    check(len(best)==size and s.validate(system,s.changed(base,best)))
    return best,dict(nonzero=len(best),radius=high,trace=trace,stats=dict(stats))
