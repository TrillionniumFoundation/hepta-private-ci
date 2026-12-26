"""Bounded HIA aggregation of realized F1 differences under a 48-tree decision head."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
from random import Random
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest

LOCK = "26dfb2d3595bb7406736b2a8c484b1792ae9454940b12ed00e577aa404b64be1"
Q = 1<<20
STEP = 20000*Q
N = 48
TIE = 10000*N*Q
BAD = (1<<64)-1


class Return:
    def __init__(self,folder):
        self.owned = []
        try:
            symbols = mapped(folder,LOCK,"return",self.owned)
            self.step = symbols["return_accumulate"]
            self.act = symbols["return_choose"]
            self.calls = Counter()
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.owned:
            os.close(self.owned.pop())

    def use(self,leaves,mask,width):
        check(len(leaves)==N and 0<=width<=12 and 0<=mask<1<<width,"action")
        state = 0
        for i,value in enumerate(leaves):
            check(type(value) is int and -STEP//2<=value<=STEP//2,"leaf difference")
            state = self.step(state,value+STEP//2,i)
            check(state!=BAD,"accumulator")
        act = self.act(state,N,mask,(1<<width)-1)
        delta = sum(leaves)
        check(state==delta+TIE and act==(mask if delta>0 else 0),"decision")
        self.calls.update(step=N,decision=1,ties=int(not delta))
        return act,delta


def test(folder):
    h = Return(folder)
    counts = Counter()
    try:
        edge = [0,1,STEP-1,STEP,STEP+1,TIE-1,TIE,2*TIE,2*TIE+1,BAD]
        for i in [*range(50),BAD]:
            for before,val in product(edge+[i*STEP+j for j in (-1,0,1) if 0<=i*STEP+j<=BAD],edge):
                legal = i<N and before<=i*STEP and val<=STEP
                check(h.step(before,val,i)==(before+val if legal else BAD),"step edge")
                counts["step_valid" if legal else "step_invalid"] += 1
        for total,num,proposal,cap in product(edge+[TIE+1],[0,47,N,49,BAD],
                                              [0,1,3,7,127,4094,4095,4096,BAD],
                                              [0,1,3,7,127,4095,4096,BAD]):
            legal = total<=2*TIE and num==N and proposal<=cap<=4095
            expected = proposal if total>TIE else 0
            check(h.act(total,num,proposal,cap)==(expected if legal else BAD),"choice edge")
            counts["choice_valid" if legal else "choice_invalid"] += 1
        rand = Random(731)
        for width in range(13):
            mask = (1<<width)-1
            for v in (-1,0,1,-STEP//2,STEP//2):
                h.use([0]*47+[v],mask,width)
            for _ in range(100):
                x = [rand.randint(-STEP//2,STEP//2) for _ in range(24)]
                leaves = x+[-v for v in x]
                rand.shuffle(leaves)
                h.use(leaves,mask,width)
                h.use([rand.randint(-STEP//2,STEP//2) for _ in range(48)],mask,width)
        return dict(source=digest(Path(__file__)),kernel=LOCK,counts=counts,full=h.calls)
    finally:
        h.close()


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
