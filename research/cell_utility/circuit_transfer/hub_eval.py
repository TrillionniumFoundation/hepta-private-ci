"""Locked subset policies. Compute all held decisions from bucket sums and histograms."""
from math import comb
from fractions import Fraction as F
import sys
import json
import numpy as np

from hub_fit import HERE,solve,transfers,validate,active,members,REMOVALS,N,ALL,require
from calls_fit import CUTS,PAY,digest

MODES = ("robust","uninterrupted","singletons")


def evaluate(b,held,m,tables):
    ids = active(m)
    x = np.array(b.responses,dtype=np.int64)[:,held,:]
    win,cost = x[:,:,0],x[:,:,1]
    ans = np.zeros((ALL+1,N,3),dtype=np.int64)
    load = np.zeros((ALL+1,N),dtype=np.int64)
    for ii,i in enumerate(ids):
        buckets = np.searchsorted(CUTS,cost[i],side="right")
        for z in range(5):
            match = (win[i]==0)&(buckets==z)
            rows = np.flatnonzero(match)
            if len(rows)==0:
                continue
            action = tables[:,ii,z]
            require(not np.any(action==i) and set(action)<=set(ids)|{-1},"invalid destination")
            means = np.zeros((N+1,3),dtype=np.int64)
            means[:N,0] = len(rows)
            means[:N,1] = win[:,rows].sum(1)
            means[:N,2] = cost[:,rows].sum(1)
            ans[:,i] += means[action]
            take = np.flatnonzero(action>=0)
            load[take,action[take]] += len(rows)
    t = ans.sum(1)
    require(np.array_equal(load.sum(1),t[:,0]),"dispatch count")
    reward = PAY*ans[:,:,1]-ans[:,:,2]
    joined = np.column_stack((reward.sum(1),t,(load>0).sum(1),load.max(1)))
    return joined,reward[:,ids],load


def fractional(x):
    return [[str(i) for i in row] for row in x]


def score(key,train,idx,test,held,lock,base):
    pick,policies = solve(train,idx)
    require(pick==lock[key],"subset selection changed")
    k = pick["k"]
    target = pick["robust"][k]
    inputs = {}
    for m in REMOVALS:
        t,rew,load = evaluate(test,held,m,policies[m])
        require(t[-1,:4].tolist()==base[key][str(m)]["selected"],"endpoints")
        inputs[m] = (t,rew,load)
    min_per_request = [min(F(int(t[s,0]),len(held)*len(active(m)))
                           for m,(t,_,_) in inputs.items()) for s in range(ALL+1)]
    sizes = [[s for s in range(ALL+1) if s.bit_count()==n] for n in range(N+1)]
    details = {}
    for m,(t,rew,load) in inputs.items():
        change = (rew[target]-rew[ALL]).tolist()
        details[str(m)] = dict(all=t[ALL].tolist(),chosen=t[target].tolist(),
                    exposure=load[target].tolist(),source_changes=change,
                    retention=bool(t[ALL,0]>0 and 20*t[target,0]>=19*t[ALL,0]),
                    individual=min(change)>=0,
                    capacity={v:t[pick[v]].tolist() for v in MODES},
                    uniform=fractional([[F(int(x),comb(N,n)) for x in t[group].sum(0)]
                                        for n,group in enumerate(sizes)]),
                    digest=digest(t.tolist()))
    worst = {v:[min_per_request[s] for s in pick[v]] for v in MODES}
    worst["uniform"] = [sum((min_per_request[s] for s in group),F(0))/len(group) for group in sizes]
    robust = worst["robust"][k]
    gates = dict(budget=k<=5,retention=all(t["retention"] for t in details.values()),
                 individual=all(t["individual"] for t in details.values()),
                 strictly_improves=all(robust>a[k] for v,a in worst.items() if v!="robust"))
    return dict(k=k,kept=members(target),cases=details,minimum_scored=worst,
                gates=gates,qualified=all(gates.values()))


def run(root):
    _,panels = validate(root)
    lock = json.loads((HERE/"hub_lock.json").read_bytes())
    base = json.loads((HERE/"call_wire.json").read_bytes())["verified"]["settings"]
    return {k:score(k,p,idx,t,held,lock,base) for k,p,idx,t,held in transfers(panels)}


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,default=str,indent=2))
