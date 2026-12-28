"""Check exact decisions on synthetic data and the already scored Seattle panel."""
from datetime import datetime,timedelta
from itertools import combinations_with_replacement
from pathlib import Path
import sys

import numpy as np

from lineage_arithmetic import load
from lineage_rule import GRID,inputs
from lineage_source import GEN,SITES,check,events,wire
from nyc_source import hours
from nyc_update import P,START,apply,learning,panel,session

GRID2=sorted(tuple(v.count(i) for i in range(6))
             for v in combinations_with_replacement(range(6),6))
W=np.array(GRID2,dtype=np.int64)
D=1048576*((W[:,None]-W[None,:])**2).sum(2)


def direct(records):
    if not records:
        return np.zeros(len(W),dtype=np.int64)
    x=np.array([p for p,y in records],dtype=np.int64)
    y=np.array([y for p,y in records],dtype=np.int64)
    return ((W@x.T-6144*y)**2).sum(1)


def test(groups,item):
    check(item["empty"]==any(not r for r in groups))
    if item["empty"]:
        check(not item["trace"] and not item["train"].any() and (item["used"]==P).all())
        return
    a,b,c,d=(direct(sum(groups[i:j],[])) for i,j in ((0,2),(2,4),(4,6),(6,10)))
    weights=(D+a+b+c).argmin(1)
    check(np.array_equal(item["used"],np.where(d[weights]<d[P],weights,P)))
    check(np.array_equal(item["train"],a+b+c))
    check(np.array_equal(item["inner"],b[(D+a).argmin(1)]+c[(D+a+b).argmin(1)]))


def synthetic():
    check(GRID2==list(GRID))
    t=datetime(2026,1,1)
    quarters=[(t+timedelta(minutes=i*15),i) for i in range(4)]
    check(hours(quarters)=={t:6})
    for r in (quarters[:3],quarters+[quarters[0]],quarters[:3]+[(t+timedelta(minutes=44),3)],
              quarters[:3]+[(quarters[-1][0],-1)],quarters[:3]+[(quarters[-1][0],1000000)]):
        check(hours(r)=={})
    rng=np.random.default_rng(103488)
    empty=[[] for _ in range(10)]
    sample=panel(empty)
    test(empty,sample)
    bank=learning()
    log=[]
    for k in range(18):
        groups=[[(tuple(int(v) for v in rng.integers(0,1025,size=6)),int(rng.integers(2)))
                 for _ in range(k+1)] for _ in range(10)]
        if k==0:
            groups=[[((512,)*6,1)] for _ in range(10)]
        case=panel(groups)
        test(groups,case)
        if k==0:
            check((case["used"]==P).all())
        if k<3:
            log.append(apply(bank,case)[0]["new"]["next"])
    check(apply(bank,sample)[0]["new"]["next"]==log[-1])
    return len(log)


def run(ab,c,native):
    keep,rate,penalty=load(native)
    check(keep)
    tasks={}
    for site in SITES:
        learners=learning()
        tasks[site]=[]
        post=np.zeros(len(W),dtype=np.int64)
        for g in GEN:
            data=events(ab,site,g)
            model,groups,item=session(data)
            test(groups,item)
            _,other,x=session(data,rate,penalty)
            check(groups==other)
            test(other,x)
            bank,policy=apply(learners,item)
            selected=bank["new"]
            post+=direct(sum(groups[6:],[]))[item["used"]]
            check(len(set(post[learners["new"].active]))==1)
            rows=sum(inputs(model,events(ab,site,g,c)["C"]),[])
            losses=direct(rows)
            tasks[site].append(dict(centers=[selected[k] for k in ("center","next")],
                                    size=selected["allowed"],n=len(rows),slack=selected["low"],
                                    loss={k:int(losses[v]) for k,v in policy.items()}))
    return dict(synthetic=synthetic(),tasks=tasks)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
