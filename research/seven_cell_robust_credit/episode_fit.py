"""Exploration on previously opened files. No observations are shared between 17-row trials."""
from collections import Counter
import json
from pathlib import Path
import sys

from cause_sources import MODE,records
from option_policy import LEVELS,Machine,audit,estimate,train
from sense_prepare import HERE,check,digest
from station_data import START,basis
from transfer_stream import DEV,NEW,members
from year_clock import outcome
from year_data import loss


GROUPS = (*DEV,*NEW,MODE)
PRICE = 64


def episodes(x):
    scale = basis(x[:START])
    cases = []
    for t in range(START,len(x)-15,17):
        gains = [outcome(*x[i-1:i+2],scale)[2] for i in range(t,t+16,2)]
        cases.append((tuple(int(g>0) for g in gains[:7]),gains[7],1))
    # Second clock: partition after the fixed scale window, one shared
    # calibration observation before the very first order.
    other = []
    for i in range(START-1,len(x),17):
        a = x[i:i+17]
        if len(a)<17:
            continue
        scores = [loss(c-b,scale)-loss(c-z,scale)-64 for b,z,c in zip(a[::2],a[1::2],a[2::2])]
        other.append((tuple(int(v>0) for v in scores[:-1]),scores[-1],1))
    check(other==cases and len(cases)==(len(x)-167)//17,"sealed schedule")
    return cases


def data(repo):
    groups = {}
    for k in GROUPS:
        entries = records(k,repo) if k==MODE else members(k,repo)
        groups[k] = [(m["oid"],episodes(x)) for m,x in entries]
    ids = [oid for g in groups.values() for oid,_ in g]
    check(len(ids)==47,"development coverage")
    return groups


def force(policy,n):
    return {k:(q,int(len(k)<3+n)) for k,(q,_) in policy.items()}


def fit(m,training):
    stats = estimate(m,training)
    policies = {}
    indices = {}
    for name,flex in (("table",False),("value",True)):
        opt,values = train(m,stats,PRICE,flex)
        check(audit(m,opt,training,PRICE)["net"]==sum(values),"trained optimum")
        arms = [force(opt,k) for k in range(4)]
        scores = [audit(m,a,training,PRICE)["net"] for a in arms]
        winner = max(range(4),key=scores.__getitem__)
        check(scores[winner]<=sum(values),"fixed budget")
        indices[name] = dict(k=winner,training=scores,adaptive=sum(values))
        policies.update({name+"0":arms[0],name+"3":arms[3],name+"_best":arms[winner],name+"_opt":opt})
    pooled = [0,0]
    for x,g,w in training:
        p = x[0]*x[1]
        pooled[p] += w*(x[6]-p)*g
    for title in ("pooled","reverse","hold","q0","q1"):
        policies[title] = {}
        for prefix in LEVELS[0]:
            p = prefix[0]*prefix[1]
            q = dict(pooled=p^int(pooled[p]>0),reverse=1-p,hold=p,q0=0,q1=1)[title]
            policies[title][prefix] = q,0
    return policies,indices


def judge(m,policies,test):
    scores = {}
    for key,rule in policies.items():
        x = audit(m,rule,test,PRICE)
        scores[key] = [x["net"],x["price"]//PRICE,x["changes"],x["right"]]
    simple = Counter()
    before = [0,0]
    by_key = Counter()
    for x,g,_ in test:
        p = x[0]*x[1]
        d = x[6]
        diff = (d-p)*g
        simple["buy"] += g
        simple["skip"] += 0
        simple["leader"] += (d if before[p]>0 else p)*g
        simple["conditional"] += (d if by_key[x[:3]]>0 else p)*g
        before[p] += diff
        by_key[x[:3]] += diff
    return dict(n=len(test),policies=scores,simple=simple)


def run(m,groups):
    trials = {}
    for target in GROUPS:
        training = [r for k,files in groups.items() if k!=target for _,rows in files for r in rows]
        policies,indices = fit(m,training)
        windows = [dict(oid=oid,**judge(m,policies,rows)) for oid,rows in groups[target]]
        totals = Counter()
        for row in windows:
            totals.update({k:v[0] for k,v in row["policies"].items()})
            totals.update(row["simple"])
        trials[target] = dict(train=len(training),test=sum(v["n"] for v in windows),files=windows,
                              calibrate=indices,totals=totals)
    return dict(folds=trials,code={f:digest(HERE/f) for f in ("episode_fit.py","option_policy.py",
                "option_kernel.json","traffic_stream.py","transfer_stream.py","cause_sources.py",
                "year_clock.py","year_data.py","station_data.py")})


if __name__=="__main__":
    machine = Machine(Path(sys.argv[1]))
    try:
        print(json.dumps(run(machine,data(Path(sys.argv[2]))),sort_keys=True,indent=2))
    finally:
        machine.close()
