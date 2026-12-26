"""Rational invariants including a full four-support interior solution."""

from fractions import Fraction as F
from itertools import product
import json
from random import Random
import projection as proj


def test():
    r=Random(888173)
    seen=set()
    verified=0
    for k in (1,2,3,4):
        law=(F(1,4),)*4
        basis={j:tuple(F(int(j==i),4) for i in range(4)) for j in range(k)}
        weights,_,_,_=proj.optimize(law,basis)
        if weights!={j:F(1,k) for j in basis}:
            raise ArithmeticError("basis")
        seen.add(len(weights))
    for size,trial in product([2,3,6,9,23],range(24)):
        freq=[r.randint(1,50) for _ in range(4)]
        p=tuple(F(x,sum(freq)) for x in freq)
        table={k:tuple(F(r.randint(-10,25),100) for _ in p) for k in range(size)}
        for k in (0,1):
            if k:
                table[size]=table[0]
            weights,_,_,_=proj.optimize(p,table)
            q=proj.combine(table,weights)
            gain=[sum(a*(1-2*b)*(v-b) for a,b,v in zip(p,q,col)) for col in table.values()]
            if max(gain)!=0 or min(weights.values())<=0 or sum(weights.values())!=1:
                raise ArithmeticError("direction")
            seen.add(len(weights))
            verified+=len(gain)
            if k==0:
                keep=q
            elif keep!=q:
                raise ArithmeticError("duplicate")
    return dict(checked=verified,distinct=sorted(seen),seed=888173,random_sets=120)


if __name__=="__main__":
    print(json.dumps(test()))
