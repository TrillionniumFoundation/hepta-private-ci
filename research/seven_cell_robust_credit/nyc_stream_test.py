"""Measure pruning and compare every proposal-dependent statistic with the original arrays."""
import json
from pathlib import Path
import random
import sys

import numpy as np

from lineage_arithmetic import load
from lineage_rule import GRID
from lineage_source import GEN,check,digest,wire
import nyc_stream as low
from nyc_source import SITES,events
from nyc_update import Learner,PEN,session,panel


def compare(driver,groups,original):
    box=low.panel(groups,driver)
    reset=low.panel(groups,driver,True)
    for k in ("folds","empty","trace","pure"):
        check(box[k]==original[k])
    for k in ("train","used","inner"):
        check(box[k]==original[k].tolist())
    check(reset["trace"]==box["trace"])
    check(reset.get("selected",low.P)==box["used"][low.START])
    return box


def bounds():
    w=np.array(GRID,dtype=np.int64)
    norm=(w*w).sum(1)
    credit=norm[:,None]-norm[None,:]+12*(w[None,:,:]-w[:,None,:]).max(2)
    check(int(credit.min())==0 and int(credit.max())==72)
    # Enumerate all centers for every ordered baseline/candidate pair.
    for i,row in enumerate(PEN):
        check(np.array_equal((row-PEN).max(1),credit[i]*1024**2))
    return digest(credit.tolist())


def boundary(fn,f):
    data=(low.U*low.IN)()
    target=(low.U*low.OUT)(*([791]*low.OUT))
    keep=list(target)
    for a,n,b,m,mode in ((None,low.IN,target,low.OUT,0),(data,low.IN,None,low.OUT,0),
                         (data,low.IN-1,target,low.OUT,0),(data,low.IN,target,low.OUT+1,0),
                         (data,low.IN,target,low.OUT,2)):
        check(fn(a,n,b,m,f,mode)==0)
    data[0]=48*1024**2+1
    check(fn(data,low.IN,target,low.OUT,f,0)==0)
    data[0]=0
    data[6]=1
    check(fn(data,low.IN,target,low.OUT,f,0)==0)
    check(list(target)==keep)
    return 7


def run(ab,native,path,library,signature):
    handles,rate,loss=load(native)
    driver,fn,f=low.bind(library,signature,loss)
    check(handles)
    rejected=boundary(fn,f)
    grid=bounds()
    rng=random.Random(116445)
    def row(i,j):
        if i==0:
            return ((512,)*6,0)
        if i==1:
            return ((1024,0,0,0,0,0),1)
        if i==2:
            return ((0,0,0,0,0,1024),1)
        if i==3:
            return ((1024,)*6,0)
        if i%3:
            return (tuple(1024*rng.randrange(2) for _ in range(6)),rng.randrange(2))
        return (tuple(rng.randrange(1025) for _ in range(6)),rng.randrange(2))
    tests=[]
    for i in range(80):
        groups=[[row(i,j) for j in range(48 if i==3 else 1+(i*k)%9)] for k in range(10)]
        if i in (4,5):
            groups[2*i-4]=[]
        outcome=compare(driver,groups,panel(groups))
        tests.append(outcome["sizes"])
    check(tests[0]==[462]*3)
    records={}
    reads=0
    for s in SITES:
        l=low.Learner()
        n=Learner()
        log=json.loads((path/f"nyc_{s}.json").read_bytes())
        for g in GEN:
            model,groups,expected=session(events(ab,s,g),rate,loss)
            actual=compare(driver,groups,expected)
            check(l.step(actual)==n.step(expected)==log[g-1]["bank"]["new"])
            records[s+str(g)]=actual["sizes"]
            reads+=len(actual["trace"])
    sizes=[x for row in records.values() for x in row]
    return dict(credit=grid,rejected=rejected,tests=len(tests),synthetic=digest(tests),table=records,
                candidates=sum(sizes),max_kept=max(sizes),pairs=len(sizes)*462**2,
                visited=sum(sizes)*462,reads=reads)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:5]),sys.argv[5])))
