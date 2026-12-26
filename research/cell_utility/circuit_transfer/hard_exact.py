"""Exact, fraction-free feasibility and minimum-norm audit for signed one-step values."""
from fractions import Fraction as F
from functools import reduce
from math import gcd

S=1<<24
CAP=8*S


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def independent(equations,anchors,width):
    """Keep original independent rows. Reductions use integers, including the RHS."""
    pivots={}
    base=[]
    conflict=dependent=False
    inputs={}
    initial=0
    for n,(x,y) in enumerate(equations):
        if len(x)!=width or not all(type(z) is int for z in (*x,y)):
            raise ValueError("integers")
        key=tuple(x)
        if key in inputs:
            if inputs[key]!=y:
                conflict=True
                dependent=True
        else:
            inputs[key]=y
            row=[*x,y]
            for j,v in sorted(pivots.items()):
                if not row[j]:
                    continue
                a,b=v[j],row[j]
                row=[a*t-b*r for t,r in zip(row,v,strict=True)]
                d=reduce(gcd,row,0)
                if d>1:
                    row=[t//d for t in row]
            lead=next((j for j in range(width) if row[j]),None)
            if lead is None:
                dependent|=row[-1]!=0
            else:
                pivots[lead]=row
                base.append((key,y))
        if n+1==anchors:
            initial=len(base)
    return base,initial,conflict,dependent


def minimum(base,width):
    # Full row rank C. Solve (C C^T) u = b via Bareiss elimination.
    if not base:
        return (F(),)*width
    rows,b=zip(*base,strict=True)
    a=[[dot(v,w) for w in rows]+[r] for v,r in base]
    n=len(a)
    prior=1
    for i in range(n):
        diag=a[i][i]
        if diag<=0:
            raise ValueError("independence")
        for j in range(i+1,n):
            p=a[j][i]
            for k in range(i+1,n+1):
                value,rem=divmod(a[j][k]*diag-p*a[i][k],prior)
                if rem:
                    raise ArithmeticError("fraction-free division")
                a[j][k]=value
            a[j][i]=0
        prior=diag
    u=[F()]*n
    for i in range(n-1,-1,-1):
        u[i]=(F(a[i][-1])-dot(a[i][i+1:n],u[i+1:]))/a[i][i]
    delta=tuple(dot(col,u) for col in zip(*rows,strict=True))
    if dot(delta,delta)!=dot(b,u) or any(dot(x,delta)!=y for x,y in base):
        raise ArithmeticError("minimum witness")
    return delta


def limits(w):
    return max(abs(w[-1]+sum(z for z in w[:-1] if z<0)),
               abs(w[-1]+sum(z for z in w[:-1] if z>0)),
               max(map(abs,w)))


def assess(w,keep,inputs):
    """All dimensions are signed Q24 integer ticks. Last binary feature is the bias."""
    width=len(w)
    if not inputs or not all(type(x) is int and abs(x)<=CAP for x in w):
        raise ValueError("parameters")
    rows=[(x,0) for x in keep]+[(x,y*S-dot(x,w)) for x,y in inputs]
    if not all(len(x)==width and x[-1]==1 and set(x)<={0,1} for x,_ in rows) or not all(
            type(y) is int and abs(y)==1 for _,y in inputs):
        raise ValueError("observation")
    base,a,conflict,dependent=independent(rows,len(keep),width)
    detail=dict(anchor_rank=a,rank=len(base),augmented_rank=len(base)+int(dependent),
                free=width-a,direct_conflict=conflict)
    if dependent:
        return dict(detail,reason="conflict" if conflict else "dependence"),w
    delta=minimum(base,width)
    if not all(dot(x,delta)==y for x,y in rows):
        raise ArithmeticError("all constraints")
    norm=dot(delta,delta)
    q=tuple(round(v+e) for v,e in zip(w,delta,strict=True))
    change=tuple(a-b for a,b in zip(q,w,strict=True))
    residuals=[dot(x,change)-y for x,y in rows]
    detail.update(norm2=norm/S**2,round_norm2=F(dot(change,change),S**2),
                  ties=sum(t.denominator==2 for t in delta),
                  keep_error=max(map(abs,residuals[:len(keep)]),default=0),
                  goal_error=max(map(abs,residuals[len(keep):])),
                  bound=limits(q))
    if norm>S**2:
        reason="radius"
    elif dot(change,change)>S**2:
        reason="round_radius"
    elif any(residuals):
        reason="round_values"
    elif limits(q)>CAP:
        reason="range"
    else:
        reason="changed" if w!=q else "identity"
    return dict(detail,reason=reason),q if reason in ("changed","identity") else w
