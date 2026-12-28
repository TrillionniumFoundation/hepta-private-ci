"""Precommitted data partition, Q24 probabilities and balanced assignment."""
from itertools import permutations
from pathlib import Path
import sys,json,math
from lineage_source import check,digest,wire

FRAME="f3ac225ffba59783596a0559c7a47ee92a7197aeb55295465d3bda4849b806b2"
TRAIN="f60c9e2d3c15af0360c19d1ceddb0da01db9ed4f782a6a5246743b478135b6cd"
S=1<<20
Q=S*16
U=(4,4,4,4)
ADAPT=("carry","resetM","resetU","resetBoth","noVeto")
BASE=("uniform","individual","pooled","isotonic","nearest","one","mean")
OTHER=("logistic","trees")
ALL=ADAPT+BASE+OTHER
GRID=[(a,b,c,16-a-b-c) for a in range(17) for b in range(17-a) for c in range(17-a-b)]
HERE=Path(__file__).resolve().parent


def read(key):
    raw=(HERE/("reg112_"+key+".json")).read_bytes()
    doc=json.loads(raw)
    check(wire(doc)==raw)
    return doc


def inputs():
    frame,train=read("frame"),read("train")
    check(digest(frame)==train["frame"]==FRAME and digest(train)==TRAIN and train["part"]=="train")
    rows=frame["rows"]
    check(len(rows)==216 and frame["partition"]==[90,36,24,66])
    families=[{k for k,m in rows[l:h]} for l,h in ((0,90),(90,126),(126,150),(150,216))]
    check(list(map(len,families))==[50,7,9,5] and len(set.union(*families))==71)
    counts=train["counts"]
    check(len(counts)==126 and all(len(r)==4 and all(type(n) is int and 0<=n<=4 for n in r) for r in counts))
    return [math.log2(m/60) for _,m in rows],counts


def dates():
    for g in range(6):
        i,j,k=15*g,90+6*g,126+4*g
        yield list(range(i,i+10)),list(range(i+10,i+15)),list(range(j,j+6)),list(range(k,k+4))


def assign(rows):
    answer=[]
    for i in range(0,len(rows),4):
        group=rows[i:i+4]
        def rank(perm):
            return -sum(r[j] for r,j in zip(group,perm,strict=True)),perm
        answer.extend(min(permutations(range(len(group))),key=rank))
    return answer


def assess(rows,labels):
    choices=assign(rows)
    loss=gain=0
    for v,y,j in zip(rows,labels,choices,strict=True):
        check(len(v)==len(y)==4 and all(type(a) is int and 0<=a<=Q for a in v))
        gain+=y[j]
        loss+=sum((Q-p)**2*n+p*p*(4-n) for p,n in zip(v,y,strict=True))
    return [loss,gain]


def view(rows):
    return [rows,assign(rows)]


def roundp(p,q):
    a,b=float(p).as_integer_ratio()
    check(0<=a<=b)
    return (2*a*q+b)//(2*b)


def rate(n,N,q):
    return (2*(n+1)*q+N+2)//(2*(N+2))
