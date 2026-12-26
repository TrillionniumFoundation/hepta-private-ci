"""Four-cell conditional utility over sums of prefix-specific return sets."""

from fractions import Fraction as Q
from itertools import product
import math

import numpy as np

import menu
import projection


SCALE=2**52
TOTAL=2**48
MODES=("S","E","D","J2")
OPTIONS=menu.OPTIONS
DIRECT=menu.DIRECT
BITS={"S":0,"E":1,"D":2,"J2":3}
ZERO=(0,0,0,0)
MODAL=(1,2)
SIGNALS=range(4)


def legal(mode):
    for m in DIRECT:
        yield (0,m)
    channels=sorted({i&BITS[mode] for i in SIGNALS})
    for f in MODAL:
        for y in product(OPTIONS,repeat=len(channels)):
            v=dict(zip(channels,y,strict=True))
            yield (f,*(v[i&BITS[mode]] for i in SIGNALS))


def tag(z,d,f):
    return int((z&f)>0)+2*int((d&f)>0)


def weights(rule,z,d):
    if rule[0]==0:
        yield 64,(0,rule[1],0)
        return
    f=rule[0]
    yield 8,(0,0,1)
    after=rule[1+tag(z,d,f)]
    if after==16:
        yield 7,(f,0,2)
        yield 49,(3,0,2)
    else:
        yield 56,(f,after,1)


def add(rows):
    return tuple(sum(a) for a in zip(*rows,strict=True))


def linear(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def branch(f,m):
    out=np.zeros(len(menu.EVENTS),dtype=np.int64)
    for w,e in weights((f,m,m,m,m),0,0):
        out[menu.EVENTS.index(e)]+=w
    return out


def fold(z,d,bands,utility,prior=True):
    # Integer event sums before evaluating any tree. The signed binary64
    # terminal utility is rounded only once, with error at most 2^-53.
    n=len(z)
    if (utility.shape!=(n,len(menu.EVENTS)) or n<1 or not np.isfinite(utility).all()
        or not np.all((utility>=-.02)&(utility<=.25))
        or any(x.shape!=(n,) or x.dtype.kind not in "iu" or not np.isin(x,SIGNALS).all()
               for x in [z,d,bands]) or n>=4096):
        raise ValueError("shape or utility range")
    # The sum of at most 4095 integers of magnitude <=2^50 fits int64.
    stats=np.zeros((4,4,4,len(menu.EVENTS)),dtype=np.int64)
    np.add.at(stats,(bands,z,d),np.rint(SCALE*utility).astype(np.int64))
    hist=np.bincount(z,minlength=4)
    totals=tuple((32*int(c)+n) if prior else int(c) for c in hist)
    if min(totals)<=0:
        raise ValueError("empty scoring cell")
    law=tuple(Q(k,sum(totals)) for k in totals)
    denom=tuple(k*64*SCALE for k in totals)
    def cast(row):
        vec=tuple(map(int,row))
        if not prior:
            return vec
        total=sum(vec)
        return tuple(32*a+total for a in vec)
    pieces=[]
    for i in SIGNALS:
        # All work after the safe int64 event sums is arbitrary precision.
        v=stats[i].astype(object)
        direct={m:cast(64*v[:,:,menu.EVENTS.index((0,m,0))].sum(1)) for m in DIRECT}
        paid={}
        for f in MODAL:
            for t in SIGNALS:
                s=np.zeros((4,len(menu.EVENTS)),dtype=object)
                for j,k in product(SIGNALS,repeat=2):
                    if tag(j,k,f)==t:
                        s[j]+=v[j,k]
                for m in OPTIONS:
                    paid[f,t,m]=cast(s@branch(f,m).astype(object))
        pieces.append((direct,paid))
    return law,denom,pieces


def lmo(part,mode,slope):
    # Maximize a linear objective over a tree on one visible subgroup.
    direct,paid=part
    options=[(linear(slope,v),(0,m),v) for m,v in direct.items()]
    bit=BITS[mode]
    for f in MODAL:
        after={}
        for key in sorted({j&bit for j in SIGNALS}):
            group=[t for t in SIGNALS if t&bit==key]
            def score(m):
                return sum(linear(slope,paid[f,t,m]) for t in group)
            after[key]=max(OPTIONS,key=score)
        rule=(f,*(after[t&bit] for t in SIGNALS))
        v=add(paid[f,t,rule[t+1]] for t in SIGNALS)
        options.append((linear(slope,v),rule,v))
    return max(options,key=lambda item:item[0])[1:]


def column(parts,mode,slope,denom):
    common=math.lcm(*(s.denominator for s in slope))
    scale=tuple(int(s*common) for s in slope)
    keys,rows=zip(*(lmo(x,mode,scale) for x in parts),strict=True)
    point=tuple(Q(a,b)-Q(1,2) for a,b in zip(add(rows),denom,strict=True))
    if min(point)<Q(-53,100) or max(point)>Q(-1,4):
        raise ArithmeticError("cell utility")
    return keys,point


def solve(law,denom,parts,mode):
    def oracle(v):
        return column(parts,mode,tuple(-p*x/n for p,x,n in zip(law,v,denom,strict=True)),denom)
    decision,p=oracle([-Q(1,2)]*4)
    weights={decision:Q(1)}
    points={decision:p}
    prev=None
    pivots=0
    for step in range(500):
        x=projection.combine(points,weights)
        sq=projection.dot(law,x,x)
        if prev is not None and sq>=prev:
            raise ArithmeticError("stationary pivot")
        prev=sq
        rule,y=oracle(x)
        slack=projection.dot(law,x,y)-sq
        if slack==0:
            if min(weights.values())<=0 or sum(weights.values())!=1 or len(weights)>4:
                raise ArithmeticError("support")
            return weights,points,step,pivots
        if slack>0 or rule in weights:
            raise ArithmeticError("oracle")
        points[rule]=y
        weights[rule]=Q()
        while True:
            pivots+=1
            target=projection.affine(law,points,list(weights))
            if min(target.values())>=0:
                weights={k:v for k,v in target.items() if v}
                break
            t=min(w/(w-target[k]) for k,w in weights.items() if target[k]<0)
            if not 0<=t<1:
                raise ArithmeticError("edge")
            weights={k:x for k,w in weights.items() if (x:=(1-t)*w+t*target[k])}
    raise ArithmeticError("pivot limit")


def f(x):
    return [str(x.numerator),str(x.denominator)]


def rounded(weights):
    keys=list(weights)
    tickets={k:int(weights[k]*TOTAL) for k in keys}
    order=sorted(keys,key=lambda k:weights[k]*TOTAL-tickets[k],reverse=True)
    for k in order[:TOTAL-sum(tickets.values())]:
        tickets[k]+=1
    if sum(tickets.values())!=TOTAL or min(tickets.values())<0:
        raise ArithmeticError("lottery")
    return tickets


def optimize(law,denom,parts,mode):
    weights,points,steps,pivots=solve(law,denom,parts,mode)
    tickets=rounded(weights)
    out={k:Q(i,TOTAL) for k,i in tickets.items()}
    def score(v):
        return projection.value(law,tuple(y+Q(1,2) for y in projection.combine(points,v)))
    exact=score(weights)
    paid=score(out)
    gap=exact-paid
    # For unrounded event utilities, include two Lipschitz perturbations
    # of less than 2/2^53 each, one at the optimum and one at deployment.
    bound=gap+Q(4,2**53)
    if not 0<=gap or bound>Q(1,10**10):
        raise ArithmeticError("excessive loss")
    record=[dict(actions=[list(x) for x in k],weight=f(w),tickets=tickets[k])
            for k,w in weights.items()]
    return dict(mode=mode,support=record,steps=steps,pivots=pivots,
                optimum=f(exact),realized=float(paid),bound=float(bound))
