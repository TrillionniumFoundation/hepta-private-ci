"""Exact minimax regret for unknown mixing, compared to a perfect free wording bit."""
from fractions import Fraction as F
from pathlib import Path
import sys

from . import price as p

check=p.check


def solve(e,c,conditional):
    check(F(0)<=e<=F(1,2) and c>=0)
    left=e+2*c
    right=(2 if conditional else 1)*e+4*c
    if left+right<1:
        ask=1/(1+right-left)
        pair=1-ask
        prior=(1-left)/(1+right-left)
        value=right/(1+right-left)
    else:
        ask,pair,prior,value=map(F,(0,F(1,2),F(1,2),F(1,2)))
    single=1-ask-pair
    check(min(single,pair,ask)>=0 and F(1,2)<=prior<=1)
    # Any mixing produces an affine combination of these two endpoints.
    check(pair+ask*left==single+ask*right==value)
    # Lower bound even for someone informed of this least favorable prior.
    utility_gain=p.price(prior,e,c)[2 if conditional else 1]
    check(value/16==min(prior,1-prior)/16-utility_gain)
    return list(map(str,(ask,pair,single,prior,value/16)))


def run():
    stamp=p.m.a.tick()
    examples={}
    total=0
    for i in range(51):
        for j in range(51):
            for flag in (False,True):
                row=solve(F(i,100),F(j,100),flag)
                total+=1
                if i in (0,10,25,50) and j in (0,2,10,25):
                    examples[str((i,j,flag))]=row
    return dict(inputs=("error_percent","fee_percent","target_aware"),
                outputs=("ask","pair_without_bit","single_without_bit","prior","regret"),
                cases=total,examples=examples),dict(total=p.m.a.elapsed(stamp))


if __name__=="__main__":
    check(len(sys.argv)==2)
    p.m.p.emit(*run(),Path(sys.argv[1]))
