"""Exact blocking of the largest household contributions to a paired improvement."""
from itertools import combinations,product
import json
import os
from pathlib import Path
import sys

from meter_source import check
from quarter_bare import mapped

LOCK = "63bb64179eb7c4971d3c8c8b6eaa3a7601f6d5d96fe7be4620824705109996bb"
POINT = 111000000
USER = 3000000
BAD = 2**64-1
LEVELS = (0,1,2,4,8)


def reference(xs,ys,k,fn):
    check(len(xs)==len(ys) and 1<=len(xs)<=37 and 0<=k<=8,"shape")
    check(all(type(z)==int and 0<=z<=USER for row in (xs,ys) for z in row),"range")
    positive = sorted((max(0,b-a) for a,b in zip(xs,ys,strict=True)),reverse=True)
    removed = sum(positive[:k])
    encoded = fn(sum(xs),sum(ys),k,removed)
    check(encoded==POINT+sum(xs)-sum(ys)+removed,"native aggregate")
    return encoded-POINT


def choose(panel,anchor,k,fn):
    check(k in LEVELS and anchor in panel,"choice")
    d = {name:reference(row,panel[anchor],k,fn) for name,row in panel.items()}
    winner = min(d,key=lambda a:(d[a],a!=anchor,list(panel).index(a)))
    check(winner==anchor or d[winner]<0,"strict qualification")
    return winner


def audit(folder):
    handles = []
    calls = proofs = 0
    try:
        fn = mapped(folder,LOCK,"retention",handles)["retention_score"]
        for gain in product((-USER,-1,0,1,USER),repeat=5):
            xs = [max(0,-v) for v in gain]
            ys = [max(0,v) for v in gain]
            for k in LEVELS:
                worst = max(-sum(gain[j] for j in range(5) if j not in drop)
                            for m in range(min(k,5)+1) for drop in combinations(range(5),m))
                check(reference(xs,ys,k,fn)==worst,"subset maximum")
                proofs += 1
        for k in range(9):
            for x,y in product((0,1,POINT//2,POINT-1,POINT),repeat=2):
                for r in sorted({0,min(USER*k,y),min(USER*k,y)//2}):
                    check(fn(x,y,k,r)==POINT+x-y+r,"boundary")
                    calls += 1
        invalid = [(POINT+1,0,0,0),(0,POINT+1,0,0),(1,1,9,0),(1,0,1,1),
                   (0,1,0,1),(1,POINT,1,USER+1),(0,POINT,8,8*USER+1)]
        for i in range(4):
            t = [0]*4
            t[i] = BAD
            invalid.append(tuple(t))
        check(all(fn(*args)==BAD for args in invalid),"rejected")
        tie = {"a":[0,0],"b":[1,0],"c":[1,1]}
        check(choose(tie,"b",1,fn)=="b","retain tie")
        check(choose(tie,"b",0,fn)=="a","adopt")
    finally:
        while handles:
            os.close(handles.pop())
    return dict(brute_force=proofs,boundary=calls,reject=len(invalid),routing_tests=2,image=LOCK)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
