"""Check all used assignment dimensions, ties, mask boundaries and deliberately absent rows."""
from itertools import product
from collections import Counter
import json
import os
from pathlib import Path
from random import Random
import sys

from parts import LOCK,winner
from quarter_bare import mapped
from sense_prepare import digest,check

MAX=4<<24


def test(credit):
    # Index is bounded before any addition. Missing entries form a zero-valued suffix.
    tally=Counter()
    for idx in product(range(20),repeat=3):
        for points in ((0,0,0),(MAX,0,0),(0,MAX,0),(0,0,MAX),(MAX,MAX,MAX)):
            i,j,k=idx
            _,y,z=points
            invalid=(i>=17 or j>17 or k==17 or k>18 or
                     j==17 and (k!=18 or y!=0) or k==18 and z!=0)
            if invalid:
                outcome=(1<<64)-1
                key="refuse"
            elif len(set(idx))<3:
                outcome=0
                key="conflict"
            else:
                outcome=1+sum(points)
                key="score"
            check(credit(*idx,*points)==outcome,"full boundary")
            tally[key]+=1
    for i in range(6):
        for z in (19 if i<3 else MAX+1,1<<63,(1<<64)-1):
            row=[0,1,2,0,0,0]
            row[i]=z
            check(credit(*row)==(1<<64)-1,"range")
            tally["outside"]+=1
    trials=Counter()
    gen=Random(241225)
    for k in range(1,4):
        for n in range(k,18):
            for t in range(20):
                m=gen.sample(range(17),n)
                matrix=[[gen.randrange((1,2,5,MAX+1)[t%4]) for _ in range(17)] for _ in range(k)]
                winner(matrix,m,credit,True,trials)
    return dict(full=tally,random=trials,library=LOCK,source=digest(Path(__file__)))


if __name__=="__main__":
    fds=[]
    try:
        fn=mapped(Path(sys.argv[1]),LOCK,"parts",fds)["part_credit"]
        print(json.dumps(test(fn),sort_keys=True,indent=2))
    finally:
        for fd in fds:
            os.close(fd)
