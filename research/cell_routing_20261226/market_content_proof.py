"""Set functions on six measured content cells. Exact finite comparisons and interpolation."""
from fractions import Fraction
from functools import cache
from hashlib import sha256
from itertools import product
from math import gcd
from pathlib import Path
import json
import sys

from massive_panel import body,require

INPUT="cd9ddcaf8c9c60fab1cd7411eafd5f79105c920f6cf8f654d525316c802203e2"
SETS=range(1,64)
BITS=(1,2,4,8,16,32)
NAMES=("dev","clean/dev","test","clean/test")


def data():
    raw=Path(__file__).with_name("market_content.json").read_bytes()
    require(sha256(raw).hexdigest()==INPUT,"valuations")
    d=json.loads(raw)["values"]
    return [d[k]["millibits"] for k in NAMES]


@cache
def blocks(s):
    if not s:
        return ((),)
    first=s&-s
    return tuple((t,*rest) for t in range(1,s+1) if t&s==t and t&first
                 for rest in blocks(s^t))


def optimum(v):
    require(len(v)==64 and v[0]==0 and all(type(x) is int and x>0 for x in v[1:]),"values")
    answer=[max((sum(v[j] for j in p),p) for p in blocks(s)) for s in range(64)]
    w,part=zip(*answer,strict=True)
    return w,part


def offers(v,w):
    # A model-specific construction. Every positive surplus involves 16 or 32.
    h=[w[s]-sum(v[i] for i in BITS if s&i) for s in range(64)]
    out={}
    for s in SETS:
        x={i:v[i] for i in BITS if i&s}
        residue=h[s&~16]
        if s&32:
            x[32]+=residue
        if s&16:
            x[16]+=h[s]-residue
        out[s]=x
    return out


def verify(v,w,x):
    require(set(x)==set(SETS),"states")
    exits=joins=0
    for s in SETS:
        row=x[s]
        require(set(row)=={i for i in BITS if s&i} and
                all(type(q) is int and q>=0 for q in row.values()) and sum(row.values())==w[s],
                "allocation")
        for j in range(1,s):
            if j&s==j:
                require(sum(q for i,q in row.items() if j&i)>=v[j],"exit")
                exits+=1
        for k in BITS:
            if not s&k:
                for i,q in row.items():
                    require(x[s|k][i]>=q,"join")
                    joins+=1
    require((exits,joins)==(602,480),"coverage")
    return [len(x),exits,joins]


def gap(v):
    return v[34]-v[2]-v[32]


def mix(basis,weights):
    require(len(basis)==len(weights)==4 and all(type(q) is int and q>=0 for q in weights)
            and any(weights),"coefficients")
    return [sum(a*y for a,y in zip(weights,r,strict=True)) for r in zip(*basis,strict=True)]


def rays(basis):
    d=list(map(gap,basis))
    require(max(d[:2])<0<min(d[2:]),"orientation")
    cross=[]
    for a,b in product((0,1),(2,3)):
        z=gcd(-d[a],d[b])
        t=[0]*4
        t[a]=d[b]//z
        t[b]=-d[a]//z
        require(gap(mix(basis,t))==0,"zero")
        cross.append(t)
    return [[int(j==i) for j in range(4)] for i in range(4)]+cross


def summarize(v):
    w,p=optimum(v)
    x=offers(v,w)
    constraints=verify(v,w,x)
    fraction,s=min((Fraction(v[j],w[j]),j) for j in SETS)
    require(s==12 and p[63]==(49,2,4,8),"binding")
    return dict(cost=w[-1]-v[-1],joint=v[-1],standalone=sum(v[i] for i in BITS),
                threshold=str(fraction),binding=s,grand=str(Fraction(v[-1],w[-1])),
                partition=p[-1],constraints=constraints,flip=gap(v),
                grand_vector=[x[63][i] for i in BITS])


def certify(basis):
    directions=rays(basis)
    values=[mix(basis,q) for q in directions]
    # A common maximizing partition at every generating ray in a half-cone
    # is still maximizing at every nonnegative linear combination therein.
    supports=[]
    for sign in (-1,1):
        group=[v for v in values if sign*gap(v)>=0]
        require(len(group)==6,"cone")
        witnesses=[set(blocks(s)) for s in range(64)]
        for v in group:
            w,_=optimum(v)
            for s in SETS:
                witnesses[s]={p for p in witnesses[s] if sum(v[a] for a in p)==w[s]}
                require(witnesses[s],"piecewise linear")
        supports.append([min(p) for p in witnesses])
    different=[i for i in SETS if supports[0][i]!=supports[1][i]]
    require(different==[34,38,42,46],"switches")
    labels=[]
    # The fraction at any state is a weighted average of the extreme-ray
    # fractions with positive partition values as weights.
    for a,v in zip(directions,values,strict=True):
        labels.append(dict(weights=a,**summarize(v)))
    best=min(Fraction(row["threshold"]) for row in labels)
    return dict(input=INPUT,order=NAMES,switches=different,rays=labels,uniform=str(best),
                certificates=supports,partitions=sum(len(blocks(i)) for i in range(64)))


if __name__=="__main__":
    sys.stdout.buffer.write(body(certify(data()))+b"\n")
