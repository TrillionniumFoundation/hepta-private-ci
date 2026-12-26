"""Five observable code laws with a common rational denominator."""
from collections import Counter
from fractions import Fraction as Q
from math import factorial
from pathlib import Path

import numpy as np

from ..student_teacher_structure import evaluate as prior

q,k,m,check = prior.q,prior.k,prior.m,prior.check
x = m.x
HERE = Path(__file__).parent
GRID = 1024
PERIODS = m.N-1
SHORT = PERIODS-m.B
UP = 7*GRID
VALUE = 1<<32
RISK = 1<<54
DEN = 660
MASS = 132*256*96
BLIND = ((5,1,0,0,0),(4,2,0,0,0),(3,1,2,0,0),(3,3,0,0,0),
         (1,1,4,0,0),(2,1,0,3,0),(1,2,0,3,0),(0,1,2,3,0))
MULTIPLICITY = (31,14,14,17,14,14,14,14)


def profiles():
    rows = []
    for b in BLIND:
        check(sum(b)==6 and b[-1]==0)
        unscaled = [v*16 for v in b]
        color = [z*w for z,w in zip(b[:4],(0,1,2,4),strict=True)]
        rows.append((unscaled,color+[96-sum(color)]))
    return tuple(rows)


def exact(v):
    check(v==int(v))
    return int(v)


def boundary():
    results = []
    for a,b in profiles():
        r = [exact((x.a.Q0*first+(1-x.a.Q0)*last)*DEN/96) for first,last in zip(a,b,strict=True)]
        check(sum(r)==DEN and min(r)>=0)
        results.append(r)
    return np.asarray(results,dtype=np.uint64)


def surrogate(rate):
    check(rate in x.RATES)
    values = np.zeros(5,dtype=np.int64)
    for j,((a,b),count) in enumerate(zip(profiles(),MULTIPLICITY,strict=True)):
        for i,code in enumerate(x.ALPHABET):
            numerator = a[i]*rate+b[i]*(256-rate)
            values[i] += count*numerator
            check(Q(numerator,256*96)==Q(int(boundary()[j,i]),DEN)*x.multiplier(rate,code))
    check(values.sum()==MASS and (values>0).all())
    return values.astype(np.uint64)


def verify(records):
    # Compute from the public world weights and the original simulated teacher traces.
    b = x.source.cert.audit
    blind,color,_ = b.weights(tuple(records))
    observed = []
    order = tuple(x.ALPHABET)
    check(len(b.SIZES)==81 and b.SIZES[0]==(1,)*4 and b.MASS%96==0)
    mass = b.MASS//96
    for teacher in range(b.N):
        codes = np.array([row[teacher][0] for row in records.values()],dtype=np.int64)
        u = tuple(int(blind[codes==v].sum()) for v in order)
        mat = np.array([color[codes==v].sum(axis=0) for v in order],dtype=np.int64)
        check(sum(u)==b.MASS and u[-1]==0 and all(t%(16*mass)==0 for t in u))
        key = tuple(t//(16*mass) for t in u)
        a,c = profiles()[BLIND.index(key)]
        check((mat[:,0]==mass*np.array(c)).all())
        check((mat[:-1,:]<=mat[:-1,:1]).all() and (mat.sum(axis=0)==b.MASS).all())
        check((mat[:-1,0]<=np.array(u[:-1])).all())
        observed.append(key)
    check(Counter(observed)==dict(zip(BLIND,MULTIPLICITY,strict=True)))
    return dict(worlds=len(records),teachers=len(observed),sizes=len(b.SIZES),den=DEN,
                blind=BLIND,profiles=profiles(),counts=MULTIPLICITY,boundary=boundary().tolist(),
                sorted_codes=order,teachers_sha256=x.digest(bytes(BLIND.index(v) for v in observed)))


def steps(rate):
    # Each entry of x.weights is floor of the exact log scaled by 2**32.
    # GRID divides its scale and half-grid ties round up.
    width = x.UNIT//GRID
    check(width*GRID==x.UNIT and width%2==0)
    values = (x.weights()[x.RATES.index(rate)]+width//2)//width
    check(0<max(values)<GRID and min(values)>-4*GRID and min(values[:-1])>0>values[-1])
    return values.astype(np.int32)


def penalties():
    # Certify floor(2**32 exp(d/GRID)) using rational Taylor bounds for one step
    # and integer interval propagation. Negative d uses reciprocal intervals.
    n = 15
    partial = sum(Q(1,factorial(i)*GRID**i) for i in range(n+1))
    limit = partial+Q(1,factorial(n+1)*GRID**(n+1))/(1-Q(1,(n+2)*GRID))
    big = 1<<128
    low_step = partial*big//1
    high_step = limit*big//1+1
    low = high = big
    neg,pos = [],[]
    for d in range(UP+1):
        check(low*VALUE//big==high*VALUE//big)
        pos.append(low*VALUE//big)
        if 1<=d<=GRID:
            check(big*VALUE//high==big*VALUE//low)
            neg.append(big*VALUE//high)
        low,high = low*low_step//big,(high*high_step+big-1)//big
    check(pos[0]==VALUE and pos[-1]>PERIODS*VALUE and (pos[-1]*MASS)<1<<64)
    return np.asarray(neg[::-1]+pos,dtype=np.uint64)
