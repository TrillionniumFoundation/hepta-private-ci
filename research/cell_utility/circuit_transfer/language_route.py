"""Retrospective leave-one-panel-out selection over frozen protected students."""
from fractions import Fraction as Q
from itertools import combinations
from pathlib import Path
import json
import sys
import numpy as np
import protected_fourth as f
import protected_value as v
import protected_stream as live

m,p,c = f.m,f.p,v.c
check = live.require
FRESH = range(4,10)
FULL = (7,)*6
ALL = tuple(range(8))


def footprint(route,ids):
    active = sorted(set(route)-{0})
    n = sum(len(ids[i])+472 for i in active)
    union = len(set().union(*(ids[i] for i in active)))+(472 if active else 0)
    base = 64*60*8
    return dict(models=active,links=sum(i.bit_count() for i in route),arrays=base+n*124*8,
                shared_centers=base+(union*64+n*60)*8)


def design(train,ids):
    # The selector has no access to the omitted panel.
    check(len(train)==3)
    def gains(j,i):
        g = [Q(row["scores"][str(i)][j]-row["scores"]["0"][j],row["fresh_size"]//6)
             for row in train]
        return min(g),sum(g)/len(g)
    points = {(j,i):gains(j,i) for j in FRESH for i in ALL}
    def select(allowed):
        return tuple(max(allowed,key=lambda i:(*points[j,i],-i.bit_count(),-i)) for j in FRESH)
    def single(i):
        g = [Q(sum(row["scores"][str(i)][4:])-sum(row["scores"]["0"][4:]),row["fresh_size"])
             for row in train]
        return min(g),sum(g)/len(g),-i.bit_count(),-i
    def score(route):
        return tuple(sum(points[j,i][t] for j,i in zip(FRESH,route)) for t in (0,1))
    options = []
    for n in range(3):
        for menu in combinations(range(1,8),n):
            route = select((0,*menu))
            g,h = score(route)
            options.append(((-g,-h,footprint(route,ids)["arrays"],menu),route))
    return dict(parent=(0,)*6,full=FULL,single=(max(ALL,key=single),)*6,
                one_teacher=select((1,2,4)),free=select(ALL),two=min(options)[1])


def evaluate(test,route,ids):
    correct = np.column_stack([test[i][:,j] for j,i in enumerate(route)])
    delta = correct.astype(int)-test[7]
    groups = f.sc.resilience(delta.sum(axis=1))
    return dict(route=list(route),counts=correct.sum(axis=0).tolist(),delta=delta.sum(axis=0).tolist(),
                rescued=int((delta>0).sum()),lost=int((delta<0).sum()),
                paired=groups,**footprint(route,ids))


def summarize(runs,ids):
    table = {}
    cap = footprint(FULL,ids)["arrays"]
    for policy in runs["first"]:
        r = [result[policy] for result in runs.values()]
        deltas = [sum(x["delta"]) for x in r]
        maximum = max(x["arrays"] for x in r)
        overall = sum(deltas)
        down = sum(d<0 for x in r for d in x["delta"])
        table[policy] = dict(correct=sum(sum(x["counts"]) for x in r),net=overall,negative_languages=down,
                             gains=deltas,peak_bytes=maximum,peak_shared=max(x["shared_centers"] for x in r),
                             wtl=[sum(x["paired"][k] for x in r) for k in ("win","tie","loss")],
                             replace=min(deltas)>=0 and overall>0 and not down and maximum<=cap)
    return table


def replay(base,supp,extra,fourth):
    x,y,old,prior,tests,teachers = live.setup(base,supp,extra)
    first = p.r.t.inputs(base,supp)["massive_panel"]
    q4,info = f.read_panel(first,extra,fourth)
    tests["f"] = (q4,np.repeat([j for _,j in info["selection"]],10),np.tile(np.arange(10),f.N))
    expected = json.loads((m.HOME/"protected_value.json").read_bytes())
    pin = json.loads((m.HOME/"protected.json").read_bytes())
    rec = json.loads((m.HOME/"protected_fourth.json").read_bytes())["all"]["rows"]
    pin["scores"]["f"] = rec
    frozen = c.cache(old)
    q = np.vstack([u for u,_,_ in tests.values()])
    ids,acts = {},{}
    for i in ALL:
        keys = set().union(*(teachers[b] for b in live.BITS if b&i))
        ids[i] = keys
        if not keys:
            acts[i] = m.top(q@(2*prior))
            continue
        rows = sorted(keys)
        model = c.build(x[rows],y[rows],prior,frozen,"factor","solve")
        check(footprint([i],ids)["arrays"]==model[0].nbytes+sum(t.nbytes for t in model[1]))
        acts[i] = m.top(c.scores(q,model,"factor"))
    panels = v.accuracy(acts,pin,tests)
    for name in ("first","v","t"):
        check(panels[name]==expected["rows"][name])
    start = 0
    choices = {}
    for name,(u,t,lang) in tests.items():
        route = design([row for key,row in panels.items() if key!=name],ids)
        check(np.array_equal(lang,np.tile(np.arange(10),len(t)//10)))
        good = {i:(a[start:start+len(t)]==t).reshape(-1,10)[:,4:] for i,a in acts.items()}
        start += len(t)
        choices[name] = {k:evaluate(good,r,ids) for k,r in route.items()}
    total = summarize(choices,ids)
    check(total["full"]["correct"]==2570 and total["parent"]["correct"]==2397)
    return dict(fourth=panels["f"],fourth_gain=v.guarantees({"f":panels["f"]})["by_panel"]["f"],
                joint=v.guarantees(panels)["common"],runs=choices,summary=total,
                digest=m.digest({str(k):a.tolist() for k,a in acts.items()}),
                retrospective=True,settlement=False,production=False)


if __name__=="__main__":
    print(m.encode(replay(*map(Path,sys.argv[1:]))).decode())
