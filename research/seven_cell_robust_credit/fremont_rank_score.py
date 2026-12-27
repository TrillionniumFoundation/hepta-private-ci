"""Integer HIA scores and a deletion guarantee with exhaustive subset checks."""
from collections import Counter
from itertools import combinations,product
import json
import os
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import amount
from quarter_bare import mapped
from scale_audit import check
from settle_split_check import digest

PIN = "7e6def89e026f397766ac8cefc2a95316787fe47dd8837093a017b6050f7e745"
LIMIT = 30000200
BAD = 2**64-1
NAMES = ("X","L0","L1","L4","L16","M")
START = ("X","L1")
KS = range(4)


class Kernel:
    def __init__(self,folder):
        self.fds = []
        self.calls = Counter()
        try:
            self.f = mapped(folder,PIN,"fremont_rank",self.fds)
            check(set(self.f)=={"load_score","remaining"})
        except Exception:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def __call__(self,label,*args):
        check(all(type(v)==int and 0<=v<=BAD for v in args))
        self.calls[label] += 1
        actual = self.f[label](*args)
        if label=="load_score":
            x,a,b,c,d,k = args
            legal = (x<=10**6 and a<=8*10**6 and 60<=b<=8000160 and
                     c<=64*10**6 and 480<=d<=64001280 and a<=c and b<=d and k in (0,1,4,16))
            v = ((4096*x+81920)*(8*a+k*c))//(8*b+k*d) if legal else BAD
        else:
            u,v,z = args
            v = LIMIT+u-v-z if max(u,v)<=LIMIT and z<=u else BAD
        check(v==actual)
        return actual


def fit(table):
    check(len(table)==8 and len({len(row) for row in table})==1 and len(table[0]) in (3,8))
    return [[sum(map(amount,row)),sum(t[1]+20 for t in row),len(row)] for row in table]


def score(name,x,group,model,kernel):
    check(name in NAMES and type(x)==int and 0<=x<=1000000 and group in range(8))
    a,b,n = model[group]
    if name=="X":
        return x*4096
    if name=="M":
        return (a*4096)//n
    c,d,_ = map(sum,zip(*model,strict=True))
    key = kernel("load_score",x,a,b,c,d,int(name[1:]))
    check(0<=key<BAD)
    return key


def allocate(name,requests,q,model,kernel):
    # Only group, calendar hour and cache are exposed to ranking.
    check(0<=q<=len(requests) and len({r[1] for r in requests})==len(requests))
    scores = [score(name,x,g,model,kernel) for g,_,x in requests]
    order = sorted(range(len(scores)),key=lambda i:(-scores[i],requests[i][1]))
    return sorted(order[:q])


def robust(frontier,panel,kernel):
    check(frontier and len(set(frontier))==len(frontier) and set(frontier)==set(panel))
    for row in panel.values():
        check(len(row)==10 and all(type(v)==int and 0<=v<=LIMIT//10 for v in row))
    parent = panel[frontier[0]]
    values = {}
    for name in frontier:
        v = panel[name]
        gain = [a-b for a,b in zip(parent,v,strict=True)]
        best = sorted((x for x in gain if x>0),reverse=True)
        values[name] = []
        for k in KS:
            raw = kernel("remaining",sum(parent),sum(v),sum(best[:k]))
            check(raw!=BAD)
            values[name].append(raw-LIMIT)
    return [max(frontier,key=lambda name:values[name][k]) for k in KS],values


def enumerate_deletions(panel,values,start):
    trials = 0
    for name,v in panel.items():
        gains = [a-b for a,b in zip(panel[start],v,strict=True)]
        worst = sum(gains)
        for k in KS:
            for drop in combinations(range(10),k):
                keep = sum(x for j,x in enumerate(gains) if j not in drop)
                worst = min(keep,worst)
                trials += 1
            check(worst==values[name][k])
    return trials


def selftest(folder):
    k = Kernel(folder)
    try:
        def run(label,grid):
            count = Counter()
            for args in product(*grid):
                count["invalid" if k(label,*args)==BAD else "valid"] += 1
            return dict(count)
        tests = run("load_score",[[0,1000000,1000001,BAD],[0,1,8000000,8000001,BAD],
                    [0,59,60,8000160,8000161,BAD],[0,1,64000000,64000001,BAD],
                    [0,479,480,64001280,64001281,BAD],[0,1,2,4,8,16,BAD]])
        sub = run("remaining",[[0,1,LIMIT,LIMIT+1,BAD]]*3)
        profiles = {"base":[10]*10,"single":[0]+[11]*9,"robust":[9]*10,"tie":[9]*10,
                    "extreme":[LIMIT//10]*10}
        picks,values = robust(list(profiles),profiles,k)
        check(picks==["robust"]*4 and values["single"]==[1,-9,-9,-9])
        n = enumerate_deletions(profiles,values,"base")
        flat = fit([[("",0,0)]*3 for _ in range(8)])
        for name in NAMES:
            check(allocate(name,[(i,str(8-i),0) for i in range(8)],2,flat,k)==[6,7])
        return dict(rank=tests,offset=sub,grid=n,calls=k.calls,unit=PIN,
                    trace=digest(wire([picks,values])))
    finally:
        k.close()


if __name__=="__main__":
    print(json.dumps(selftest(Path(sys.argv[1])),sort_keys=True,indent=2))
