"""Minimum integer norm with equality constraints, grouped repeated columns and finite certificates."""
from fractions import Fraction as Q
from itertools import product
from math import ceil,floor,isqrt,prod

from hard_exact import S,CAP,dot,independent,minimum,limits


def columns(base):
    # Groups in ascending order of first occurrence. Zero columns are optimally zero.
    rows,_=zip(*base,strict=True)
    index={}
    for i,k in enumerate(zip(*rows,strict=True)):
        if any(k):
            index.setdefault(k,[]).append(i)
    return tuple(index),tuple(tuple(indices) for indices in index.values())


def reduce_system(keys,rhs):
    width=len(keys)
    rows=[[Q(x) for x in (*record,r)] for record,r in zip(zip(*keys,strict=True),rhs,strict=True)]
    pivots=[]
    for j in range(width):
        i=len(pivots)
        p=next((k for k in range(i,len(rows)) if rows[k][j]),None)
        if p is None:
            continue
        rows[i],rows[p]=rows[p],rows[i]
        pivot=rows[i][j]
        rows[i]=[x/pivot for x in rows[i]]
        for k in range(len(rows)):
            if i!=k and rows[k][j]:
                s=rows[k][j]
                rows[k]=[x-s*y for x,y in zip(rows[k],rows[i],strict=True)]
        pivots.append(j)
    if len(pivots)!=len(rows):
        raise ValueError("rank not full")
    return tuple(i for i in range(width) if i not in pivots),dict(zip(pivots,rows,strict=True))


def span(center,size,budget):
    # Square after multiplying by the center denominator to avoid floating roots.
    if budget<0 or size<=0:
        raise ValueError("distance")
    top=center.numerator
    d=center.denominator
    r=isqrt(floor(budget*size*d*d))
    return range(-((r-top)//d),(top+r)//d+1)


def candidate(groups,width,free,pivots,guess):
    totals=[0]*len(groups)
    for i,v in zip(free,guess,strict=True):
        totals[i]=v
    for i,row in pivots.items():
        value=row[-1]-sum(row[k]*totals[k] for k in free)
        if value.denominator!=1:
            return None
        totals[i]=int(value)
    w=[0]*width
    for k,group in enumerate(groups):
        q,r=divmod(totals[k],len(group))
        for j,i in enumerate(group):
            w[i]=q+int(j<r)
    return tuple(w)


def integer_minimum(base,width,cap=500000):
    if not base or cap<=0:
        raise ValueError("domain")
    u=minimum(base,width)
    floor_norm=dot(u,u)
    keys,groups=columns(base)
    free,pivots=reduce_system(keys,[r for _,r in base])
    means=[sum(u[i] for i in group) for group in groups]
    for g in groups:
        if len({u[i] for i in g})!=1:
            raise ArithmeticError("column projection")
    witness=None
    examined=0
    def search(ranges):
        nonlocal witness,examined
        if prod(map(len,ranges))>cap:
            return False
        for guess in product(*ranges):
            examined+=1
            z=candidate(groups,width,free,pivots,guess)
            if z is None:
                continue
            norm=dot(z,z)
            if witness is None or norm<witness[0]:
                witness=norm,z,guess
        return True
    out=dict(rank=len(base),groups=len(groups),free=len(free),continuous=floor_norm)
    for distance in (0,1,2):
        ranges=[range(floor(means[k])-distance,ceil(means[k])+distance+1) for k in free]
        search(ranges)
        if witness is not None:
            break
    if witness is None:
        return None,dict(out,complete=False,examined=examined)
    bound=witness[0]-floor_norm
    ranges=[span(means[k],len(groups[k]),bound) for k in free]
    if any(x not in r for x,r in zip(witness[2],ranges,strict=True)):
        raise ArithmeticError("incumbent excluded")
    if not search(ranges):
        return None,dict(out,complete=False,examined=examined)
    norm,z,guess=witness
    if not all(dot(x,z)==r for x,r in base):
        raise ArithmeticError("system")
    penalty=sum((s-t)**2 for s,t in zip(u,z,strict=True))
    if penalty!=norm-floor_norm or penalty>bound:
        raise ArithmeticError("projection")
    return z,dict(out,complete=True,examined=examined,norm=norm,excess=penalty,budget=bound,
                  combinations=prod(map(len,ranges)),free_totals=guess)


def repair(w,anchors,new,original,record):
    equations=[(x,0) for x in anchors]+[(x,y*S-dot(w,x)) for x,y in new]
    base,_,clash,invalid=independent(equations,len(anchors),len(w))
    if clash or invalid or len(base)!=record["rank"] or record["norm2"]>1:
        raise ValueError("noneligible")
    solution,proof=integer_minimum(base,len(w))
    if not proof["complete"]:
        return w,dict(proof,result="unknown")
    if proof["continuous"]!=record["norm2"]*S**2:
        raise ArithmeticError("continuous reference")
    if record["reason"] in ("changed","identity"):
        earlier=tuple(v-p for v,p in zip(original,w,strict=True))
        if dot(earlier,earlier)!=proof["norm"]:
            raise ArithmeticError("original solution not optimal")
        solution=earlier
    if any(dot(x,solution)!=r for x,r in equations):
        raise ArithmeticError("original equations")
    v=tuple(p+z for p,z in zip(w,solution,strict=True))
    if proof["norm"]>S**2:
        return w,dict(proof,result="radius")
    if limits(v)>CAP:
        return w,dict(proof,result="range")
    return v,dict(proof,result="changed" if v!=w else "identity")
