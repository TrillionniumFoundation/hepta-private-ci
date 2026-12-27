"""Fixed common CVaR threshold and interval-valued terminal probability. No continuing actions."""
from collections import Counter
from contextlib import closing
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from quarter_bare import mapped
from scale_audit import check

PIN = "1b00137b3a28f75e9cac93e21da1747b1283eb450ba87cdf16615eb71c74f319"
P,U,BAD = 10**9,10**6,2**64-1


def ref(lo,hi,c,e):
    if not (lo<=hi<=P and c<=2*U and e<=4*U):
        return BAD
    eta,fee = F(e,U)-1,F(c,U)
    def value(x):
        return x-5*max(0,-x-eta)
    v = {0:value(-fee)}
    for a,q in ((4,1-F(hi,P)),(5,F(lo,P))):
        v[a] = q*value(1-fee)+(1-q)*value(-1-fee)
    return max(v,key=v.get)


class Offset:
    def __init__(self,path):
        self.fd,self.events = [],Counter()
        self.fn = mapped(path,PIN,"offset",self.fd)["terminal"]

    def close(self):
        while self.fd:
            os.close(self.fd.pop())

    def __call__(self,*args):
        check(len(args)==4 and all(type(v) is int and 0<=v<=BAD for v in args))
        out = self.fn(*args)
        check(out==ref(*args))
        self.events[out] += 1
        return out


def verify(api):
    bound = [0,1,P//2-1,P//2,P//2+1,P-1,P,P+1,BAD]
    costs = [0,1,U-1,U,2*U-1,2*U,2*U+1,BAD]
    grid = [0,1,U-1,U,2*U,3*U,4*U-1,4*U,4*U+1,BAD]
    for x in product(bound,bound,costs,grid):
        api(*x)
    rng = random.Random(65403)
    for i in range(16000):
        c = rng.randrange(2*U+1)
        h = rng.randrange(-U,U+1)
        a = min(U,U-h)
        d = 2*U+5*(U-h)
        s = P*(U+5*a)//d
        p = max(0,min(P,s+rng.randrange(-2,3)))
        if i%2:
            api(p,min(P,p+rng.randrange(P//5)),c,c+U+h)
        else:
            api(max(0,P-p-rng.randrange(P//5)),P-p,c,c+U+h)
    for j in range(17):
        for k in range(j,17):
            for c in range(0,2*U+1,U//4):
                for e in range(0,4*U+1,U//8):
                    api(j*P//16,k*P//16,c,e)
    # One population, one shared threshold. Compare optimal terminal head to direct tail sorting.
    actions = Counter()
    for j in range(101):
        p = F(j,100)
        values = {0:F(0)}
        for a,s in ((4,1-p),(5,p)):
            risk = 2*min(F(1),20*(1-s))-1
            values[a] = 2*s-1-risk/4
        best = max(values.values())
        table = []
        for eta in (-1,0,1):
            a = api(j*P//100,j*P//100,0,(1+eta)*U)
            t = F(-eta,4)
            if a==0:
                t -= 5*max(0,-eta)
            else:
                s = p if a==5 else 1-p
                t += 2*s-1-5*(1-s)*(1-eta)
            table.append((t,a))
        v,k = max(table)
        check(v==best==values[k])
        actions[k] += 1
    return dict(manifest=PIN,cases=sum(api.events.values()),outputs=dict(api.events),
                populations=sum(actions.values()),optimal=dict(actions))


if __name__=="__main__":
    with closing(Offset(Path(sys.argv[1]))) as api:
        print(json.dumps(verify(api),sort_keys=True,indent=2))
