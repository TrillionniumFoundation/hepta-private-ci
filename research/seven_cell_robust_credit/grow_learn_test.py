"""Batch cost identity, causal availability, candidate synthesis, and empty leaves."""
from datetime import date,timedelta
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import sys

from deferred_check import wire
from grow_learn import costs,describe,panel,predict,sumup,synthesize
from grow_numeric import Machine,RULES
from hour_numeric import Kernel
from scale_audit import check
from settle_split_check import digest


def plain(values,targets,kind):
    k,a = RULES[kind]
    n = len(values)
    diff = sum(y-r for r,y in values)
    s = sum(y for _,y in values)
    loss = 0
    for x,y in targets:
        point = [x,x+Fraction(diff,n+a),Fraction(s+a*x,n+a)][k]
        loss += (point-y)**2
    return loss


def collect(xy):
    return sumup((1,x,y,x*x,y*y,x*y) for x,y in xy)


def run(first,second):
    base,learner = Kernel(first),Machine(second)
    try:
        grid = [[],[(0,0)],[(4096000000,0)],[(0,4096000000)],[(200,500),(330,51),(0,55)]]
        n = 0
        for u,v,k in product(grid,grid,range(len(RULES))):
            check(costs(collect(u),collect(v),k)==plain(u,v,k))
            n += 1
        requests = [(f"{date(2020,1,1)+timedelta(days=j)}T{h:02}",(j*17+h*h)%202)
                    for j in range(60) for h in range(24) if (j+3*h)%17]
        err = {s:abs((x*43)%180-x) for s,x in requests}
        full = describe(requests,99,base)
        for i in (1,9,29,59):
            prefix = [(s,x) for s,x in requests if s<=full[i-1][-1][0]]
            check(describe(prefix,99,base)==full[:i])
        train = {"simulated":panel(requests,err,base)}
        proto = []
        artifacts = []
        for i in range(5):
            variants,lock = synthesize(proto,train,learner)
            check(len(variants)==6)
            props = []
            for route,weights,_ in variants:
                keys = predict(learner,route,weights["simulated"],full)
                check(len(keys)==len(set(keys))==sum(len(g)//4 for g in full))
                props.append(digest(wire(keys)))
            artifacts.append([digest(wire(lock)),len(set(props))])
            proto = lock["candidates"][1]["program"]
        empty = [("2020-03-%02dT01"%d,0) for d in range(1,20)]
        sample = panel(empty,dict(empty),base)
        check(sample["cut"]==0)
        paths,_ = synthesize([],{"empty":sample},learner)
        check(len(paths)==6)
        return dict(simulated=True,exact=n,depth_test=artifacts,prefixes=4,
                    hours=len(err),grow=learner.calls,cache=base.calls)
    finally:
        base.close()
        learner.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
