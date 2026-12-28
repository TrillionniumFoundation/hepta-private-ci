"""Independent interval check of the surviving tables. Only the candidate code is under test."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg57_bank import load,freeze,choose

Q=2**32
H=F(1,2)
DEN=10**21
HERE=Path(__file__).resolve().parent


def losses(table,y,s):
    v=F(0)
    for a,i,j in product(range(2),repeat=3):
        p=(y if a else 1-y)*(s if i!=j else (y-s if i else 1-y-s))
        v+=p*(F(table[a][i+j],Q)-y)**2
    return v


def coeff(f):
    a,b,c,d=(f(F(i,3)) for i in range(4))
    u=27*b-8*a-d
    v=27*c-8*d-a
    w=(a,(2*u-v)/18,(2*v-u)/18,d)
    check(f(H)==(w[0]+3*w[1]+3*w[2]+w[3])/8)
    return w


def split(row):
    left=[]
    right=[]
    while row:
        left.append(row[0])
        right.append(row[-1])
        row=[(x+y)/2 for x,y in zip(row,row[1:])]
    return left,right[::-1]


def prove(bound,poly):
    pending=[(0,poly)]
    depth=0
    leaves=0
    while pending:
        i,row=pending.pop()
        depth=max(i,depth)
        check(i<80 and row[0]<bound and row[-1]<bound)
        if max(row)<bound:
            leaves+=1
            continue
        pending.extend((i+1,x) for x in split(row))
    return [depth,leaves]


def run(folder):
    data=json.loads((HERE/"reg60_grid.json").read_bytes())
    check(digest(data)=="d76892da73f51f5a0d8e67f68b564b193e0731902b26fd827451a127ed11534f")
    owned,head,pick=load(folder)
    lo,hi=[F(x,DEN) for x in data["envelope"]["envelope"]]
    check(owned and 0<hi-lo<=F(1,DEN))
    seen=[]
    for p,r,q,t,*_ in data["feasible"]:
        table=[[p,r,Q-r],[t,Q-t,Q-q]]
        banks=freeze(head,p,r,0),freeze(head,q,t,1)
        for a,i,j in product(range(2),repeat=3):
            check(choose(pick,banks[a],(i,j))==table[a][i+j])
        if [p,r]==[q,t]==data["optimal"]:
            checked=[prove(hi,coeff(lambda x:losses(table,x,0))),
                     prove(hi,coeff(lambda x:losses(table,x/2,x/2))),
                     prove(hi,coeff(lambda x:losses(table,1-x/2,x/2)))]
            y=F(data["envelope"]["critical"][0],DEN)
            check(lo<losses(table,y,y)<hi)
            seen.append(dict(table=table,bound=checked))
        else:
            probes=[(H+F(1,20000),0),(H-F(1,20000),0)]
            probes.extend((y,y) for y in [F(3066967,10**8),F(3066904,10**8)])
            score,y,s=max((losses(table,y,s),y,s) for y,s in probes)
            check(score>hi)
            seen.append(dict(table=table,y=str(y),s=str(s),excess=str(score-hi)))
    check(len(seen)==6 and sum("bound" in item for item in seen)==1)
    return dict(tables=seen,checks=8*len(seen))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
