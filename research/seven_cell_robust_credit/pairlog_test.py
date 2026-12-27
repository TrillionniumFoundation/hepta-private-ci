"""Check the HIA lower logarithm and the continuous-threshold enclosure on finite examples."""
from collections import Counter
from decimal import Decimal,localcontext
from fractions import Fraction as F
import json
import os
from pathlib import Path
import random
import sys

from pairlog import BIAS,D,ETA,G,PIN,TOP,certificate,lower,mapped,native,reduce_laws,scores,summary
from scale_audit import check


def oracle(x):
    y = min(F(x,G),1)
    z = y-y*y/(2*min(1,1+y))
    return int(z*G//1)


def make(i,rng):
    law = Counter()
    for _ in range(7):
        x = F(rng.randint(-TOP[i],G),G)
        n = rng.randrange(1,8)
        law[x,n] += F(1,7)
    return dict(law)


def run(image,owned):
    fn = mapped(image,PIN,"pairlog",owned)["log_lower"]
    rng = random.Random(7104)
    n = 0
    with localcontext() as ctx:
        ctx.prec = 55
        for x in [-90000000,-89999999,-1,0,1,G-1,G,G+1,3*G]+[rng.randint(-9*G//10,G) for _ in range(4096)]:
            ref = native(fn,x)
            check(ref==oracle(x)==int(lower([x])[0]))
            check(Decimal(ref)/G<=(1+Decimal(x)/G).ln())
            n += 1
    for value in (0,1,G//10-1,2*G+1,2**64-1):
        check(fn(value)==2**64-1)
    total = 0
    rows = []
    for _ in range(64):
        pair = [(make(j,rng),make(j,rng)) for j in (0,1)]
        coded = [reduce_laws(a,b,j) for j,(a,b) in enumerate(pair)]
        rows.append(coded)
        for i in range(3):
            sample = [coded[i]] if i!=2 else coded
            raw = [pair[i]] if i!=2 else pair
            grid = summary([sample],i)
            v = scores([sample],i,grid)[0]
            def y(t):
                def hinge(law,cut):
                    return sum(p*max(F(),-r-cut) for (r,_),p in law.items())
                a = F(ETA[i],G)
                return t-a+20*sum(hinge(p,t)-hinge(q,a) for p,q in raw)/len(raw)
            for x,got in zip(grid,v[2:],strict=True):
                check(got*D[i]<=y(F(x,G))*G)
            least = int(lower(v[2:]).min())
            for a,b in zip(grid,grid[1:]):
                z = y(F(a+b,2*G))/D[i]
                check(least<=oracle(int(z*G//1)))
                total += 1
    test = certificate(rows,fn,17)
    check(test==certificate(rows,fn,11))
    return dict(log_cases=n,invalid=5,midpoints=total,grid=test)


if __name__=="__main__":
    resources = []
    try:
        print(json.dumps(run(Path(sys.argv[1]),resources),sort_keys=True,indent=2))
    finally:
        while resources:
            os.close(resources.pop())
