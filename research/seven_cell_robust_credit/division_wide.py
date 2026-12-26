"""Strict conditional comparison with an independent arbitrary-precision verifier."""
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from quarter_bare import mapped
from sense_prepare import check,digest
from set_value_math import D,MASS

LIMIT = D*MASS
N = MASS//2
INVALID = 2**64-1
LOCK = "f334373b8f5dcf3f06026761a88cfd2dfed937c7a325405ebad251295bddab78"


class Choice:
    def __init__(self,path):
        self.owned = []
        self.call = mapped(path,LOCK,"division",self.owned)["division_act"]
        self.total = 0

    def choose(self,value,den,blank):
        check(all(type(n) is int for n in (value,den,blank)) and
              0<=value<=den<=LIMIT and 0<=blank<=N,"domain")
        bit = self.call(value,den,blank)
        check(bit==int(value*(N-blank)>den*blank),"wide integer comparison")
        self.total += 1
        return bit

    def close(self):
        while self.owned:
            os.close(self.owned.pop())


def test(path):
    kernel = Choice(path)
    rng = random.Random(731)
    illegal = 0
    boundary = 0
    try:
        values = [0,1,2,N-1,N,2**32-1,2**32,2**32+1,LIMIT-1,LIMIT,LIMIT+1,INVALID]
        for x,y,g in product(values,values,values):
            if x<=y<=LIMIT and g<=N:
                kernel.choose(x,y,g)
            else:
                check(kernel.call(x,y,g)==INVALID,"reject")
                illegal += 1
        for _ in range(24000):
            den = rng.randrange(1,LIMIT+1)
            g = rng.randrange(N+1)
            for x in (rng.randrange(den+1),min(den,(den*g)//max(1,N-g))):
                kernel.choose(x,den,g)
                if x<den:
                    kernel.choose(x+1,den,g)
        for g in [1,N//3,N//2-1,N//2]:
            for factor in [1,257,LIMIT//(N-g)]:
                x,y = g*factor,(N-g)*factor
                check(kernel.choose(x,y,g)==0 and kernel.choose(x-1,y,g)==0,"tie")
                if x<y:
                    check(kernel.choose(x+1,y,g)==1,"above")
                boundary += 1
        # Consecutive legal numerators can differ by only one scale unit.
        for scale in (1,2,2**30):
            g = 1
            x = scale
            y = scale*(N-1)-1
            check(kernel.choose(x,y,g)==1 and kernel.choose(x,y+1,g)==0 and
                  kernel.choose(x,y+2,g)==0,"one-unit product gap")
        return dict(code=digest(Path(__file__)),kernel=LOCK,valid=kernel.total,illegal=illegal,
                    equalities=boundary,one_unit=3,maximum=LIMIT*N)
    finally:
        kernel.close()


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),indent=2,sort_keys=True))
