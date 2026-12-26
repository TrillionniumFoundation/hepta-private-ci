"""List the two questions of every missing recording separately and check the bound."""

import itertools
import json
import math

import numpy as np

import omission
import outcome_table as reference


def direct(rows,records,m):
    # Every row chooses z, confidence for command, confidence for color.
    lo,hi=1.,-1.
    options=list(itertools.product(range(4),range(2),range(2)))
    for cases in itertools.product(options,repeat=m):
        extra=np.zeros_like(rows)
        for z,x,y in cases:
            extra[x,z]+=1
            extra[2+y,z]+=1
        n=np.tile((rows+extra).reshape(1,16),(6,1))
        out=[]
        for key in ("A","B"):
            mass,fee=records[key]
            tail=np.concatenate([mass+extra*(1-fee)/4,mass+extra*(1-math.exp(-4)*fee)/4])
            out.append(reference.risk(n,tail.reshape(6,16)).reshape(2,3).mean(1))
        lo=min(lo,float(out[0][0]-out[1][1]))
        hi=max(hi,float(out[0][1]-out[1][0]))
    return [lo,hi]


def example(rng):
    n=rng.integers(0,14,(4,4))
    n[0,0]=0
    records={}
    for k in ("A","B"):
        fee=1+(np.exp(2/32)-1)*rng.random((3,4,4))
        reward=rng.random((3,4,4))
        mass=n*(1-np.exp(-4*reward)*fee)/4
        records[k]=mass,fee
    return n,records


def run():
    rng=np.random.default_rng(141899)
    worst=0.
    for t in range(72):
        rows,records=example(rng)
        m=t%3
        exact=direct(rows,records,m)
        calc=omission.ranges(rows,records,[("A","B")],m)
        got=calc["outer_intervals"]["A minus B"]
        worst=max(worst,max(abs(x-y) for x,y in zip(exact,got,strict=True)))
    if worst>2e-15:
        raise AssertionError(worst)
    n,rec=example(rng)
    big=omission.ranges(n,rec,[("A","B")],17)
    interval=big.pop("outer_intervals")["A minus B"]
    count=0
    for _ in range(1000):
        extra=np.zeros_like(n)
        for z,x,y in zip(rng.integers(4,size=17),rng.integers(2,size=17),
                         rng.integers(2,size=17),strict=True):
            extra[x,z]+=1
            extra[2+y,z]+=1
        value=[]
        for k in ("A","B"):
            s,f=rec[k]
            gain=rng.random(s.shape)
            full=s+extra*(1-np.exp(-4*gain)*f)/4
            value.append(reference.risk(
                np.tile((n+extra).reshape(1,16),(3,1)),full.reshape(3,16)
            ).mean())
        if not interval[0]<=value[0]-value[1]<=interval[1]:
            raise ArithmeticError("random witness outside")
        count+=1
    print(json.dumps(dict(exhaustive=72,max_error=worst,large_case=big,
                          fixtures_within_relaxation=count)))


if __name__=="__main__":
    run()
