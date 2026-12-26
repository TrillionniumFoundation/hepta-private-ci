"""Private synthetic outcome generation with no external reads or service calls."""
from random import Random
from fractions import Fraction as F
from math import lcm
import json

Q=F(243934234,277063967)
A=F(293,330)
H=26668
N=199249
M=64
D=F(1,250)
CASES={"strong":(A,A+D),"inverse":(1-A,1-A-D),"boundary":(Q,Q+2*D),
       "weak":(F(1,2),F(1,2)+D),"opposite":(A,1-A),"constant":(A,F(1)),
       "bad_truth":(Q,A+D)}
STAMPS=(128,1024,4096,8192,16384,H)


def check(x):
    if not x:
        raise ValueError("wrong study input")


def stage(seed,i,name):
    check(len(bytes.fromhex(seed))==32 and i in range(5))
    p,w=CASES[name]
    base=bytes.fromhex(seed)+bytes([i])+name.encode()
    rng=Random(base+b"/trial")
    coin=Random(base+b"/audit")
    den=lcm(p.denominator,w.denominator)
    a,b=int(den*p),int(den*w)
    counts=[0]*4
    audit=[0]*2
    blind=[]
    hits=0
    for j in range(1,N+1):
        u=rng.randrange(den)
        x,y=int(u<a),int(u<b)
        if j<=H:
            hits+=x
            if j in STAMPS:
                blind.append(hits)
        now=coin.randrange(M)==0
        if now:
            # Deliberately invalid measurement channel. The independent direct comparator
            # still sees X. No such result may enter even the simulated consumer.
            label=y if name=="bad_truth" else x
            audit[label]+=1
            idx=1+label if label==y else 3*label
        else:
            idx=1+y
        counts[idx]+=1
        if sum(audit)==H:
            break
    check(len(blind)==len(STAMPS))
    return [counts,audit,blind]


def collect(seed,i):
    return {k:stage(seed,i,k) for k in CASES}


def complete(seed,i,schedule):
    check(len(bytes.fromhex(seed))==32 and i in range(5))
    out={}
    for k,n in schedule.items():
        check(k in CASES and type(n) is int and 0<=n<=H)
        p=CASES[k][0]
        rng=Random(bytes.fromhex(seed)+bytes([i])+k.encode()+b"/extra")
        hits=sum(rng.randrange(p.denominator)<p.numerator for _ in range(n))
        out[k]=[n-hits,hits]
    return out
