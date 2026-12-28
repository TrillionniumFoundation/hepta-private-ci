"""Exact separation by successive planar cuts. No floating point LP solver."""
from fractions import Fraction
from math import gcd
from pathlib import Path
import json
import sys

from lineage_rule import D,GRID
from lineage_source import check,digest,wire
from reg50_step import K,T,move
from reg51_exact import polynomial


def dot(r,w):
    return r[0]*w[0]+r[1]*w[1]+r[2]*w[2]


def boundary(row,prior):
    # A point w=(den,x,y) represents (x/den,y/den), with den>0.
    # Choose a point and a direction on a*den + b*x + c*y = 0.
    a,b,c=row
    if b==c==0:
        check(a<0)
        return None,[]
    if b:
        point=(abs(b),-a if b>0 else a,0)
    else:
        point=(abs(c),0,-a if c>0 else a)
    direction=(0,-c,b)
    lo=hi=None
    for i,v in enumerate(prior):
        intercept=dot(v,point)
        slope=dot(v,direction)
        if not slope:
            if intercept<0:
                return None,[i]
        elif slope>0:
            x=Fraction(-intercept,slope)
            if lo is None or x>lo[0]:
                lo=x,i
        else:
            x=Fraction(-intercept,slope)
            if hi is None or x<hi[0]:
                hi=x,i
        if lo and hi and lo[0]>hi[0]:
            return None,[lo[1],hi[1]]
    q=lo[0] if lo else hi[0] if hi else Fraction(0)
    w=tuple(u*q.denominator+v*q.numerator for u,v in zip(point,direction,strict=True))
    check(w[0]>0 and dot(w,row)==0 and all(dot(w,r)>=0 for r in prior))
    return tuple(x//gcd(*w) for x in w),[]


def score(terms,t):
    return tuple((a*t+b)*t+c for a,b,c in terms)


def challenger(table,w):
    best=None
    for j,terms in table.items():
        a,b,c=(dot(x,w) for x in zip(*terms,strict=True))
        check(a>=0 and (a or b==0))
        t=max(0,min(T,(-b+a)//(2*a))) if a else 0
        v=((a*t+b)*t+c,j,t)
        if best is None or v<best:
            best=v
    return best


def feasible(table,choice):
    subject=score(table[choice[0]],choice[1])
    cons=[(0,1,0),(0,0,1)]
    names=[(-1,0),(-1,1)]
    w=(1,0,0)
    while True:
        value,j,t=challenger(table,w)
        if value==dot(subject,w):
            return w,[],len(cons)-2
        better=score(table[j],t)
        row=tuple(x-y for x,y in zip(better,subject,strict=True))
        check(dot(row,w)<0 and (j,t) not in names)
        candidate,subset=boundary(row,cons)
        if candidate is None:
            return None,[names[i] for i in subset]+[(j,t)],len(cons)-1
        w=candidate
        cons.append(row)
        names.append((j,t))


def schedule(site):
    path=site["path"]
    b=tuple(sum(GRID[j][i] for j in path) for i in range(6))
    ids=sorted(set(path))
    table={j:[polynomial(v,b,j,False) for v in site["moments"]] for j in ids}
    heads=[(p,z,o) for p,z,o in site["heads"] if z+o]
    options=[]
    for j in ids:
        terms=[]
        for p,z,o in heads:
            a=sum(x*y for x,y in zip(b,p,strict=True))
            d=K*sum(x*y for x,y in zip(GRID[j],p,strict=True))-a
            terms.append((a*T+K*T//2,d,z,o))
        for t in range(T+1):
            c=sum(z*x*x+o*(D-x)**2 for a,d,z,o in terms for x in [(a+d*t)//(K*T)])
            options.append((c,j,t))
    return table,sorted(options)


def site_bound(site):
    table,options=schedule(site)
    reset=site["reset"]
    _,j,t=challenger(table,(1,0,0))
    check((reset,j,t) in options)
    records=[]
    count=0
    for loss,j,t in options:
        w,bad,n=feasible(table,(j,t))
        count+=n
        if w is None:
            records.append([j,t,bad])
            continue
        check(loss<=reset)
        return dict(total=len(options),free=options[0],price=loss,action=[j,t],weight=w,
                    gain=reset-loss,better=sum(c<loss for c,j,t in options),
                    steps=count,rejections=len(records),proof=digest(records)),records
    raise AssertionError("empty feasible set")


def run(folder):
    raw=json.loads((folder/"reg52_source.json").read_bytes())
    check(digest(raw)=="3de46f73526aa2b1793686ce86ca75637414b59cbfcfa19e949262204ecf8a97")
    report={}
    for s,v in raw.items():
        report[s],_=site_bound(v)
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
