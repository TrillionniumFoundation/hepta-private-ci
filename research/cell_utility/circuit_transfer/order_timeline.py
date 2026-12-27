"""All 24 possible orders of the four simulated batches. Never shuffle predictions in place."""
from collections import Counter
from dataclasses import replace
from itertools import permutations
from pathlib import Path
import json
import sys
from statistics import median

import order_guard as g
import order_value as v

u,t,check = v.u,v.t,g.check
ORDERS = list(permutations(range(4)))
RULE = ("domain","length",1)


def rows_for(train,held,h,seen,now):
    test = [r for r in held if r.number==now and r.owner==h]
    if not test:
        return []
    prior = [r for r in held if r.number in seen]
    own = [r for r in prior if r.owner==h]
    global_groups,past = {r.group for r in prior},{r.group for r in own}
    models = (t.fit(train+own),t.fit(train+prior))
    nodes = {}
    result = []
    for r in test:
        a = [v.prepare(m,r.cues,r.target,nodes) for m in models]
        kind = int(r.group not in global_groups)+int(r.group not in past)
        result.append([kind,len(r.target),*a])
    return result


def all_orders(rows,split,base):
    held = [r for r in rows if r.group in split[2]]
    check(all(r.number in range(4) for r in held))
    train = [[r for r in rows if r.group in split[0] and r.owner!=h] for h in range(4)]
    cache = {}
    for order in ORDERS:
        events = []
        for d,j in enumerate(order):
            before = frozenset(order[:d])
            for h,name in enumerate(u.NAMES):
                key = h,before,j
                if key not in cache:
                    cache[key] = rows_for(train[h],held,h,before,j)
                data = cache[key]
                if data:
                    events.append([d,name,data])
        events.sort()
        if order==ORDERS[0]:
            check(events==base)
        if order==ORDERS[-1]:
            # Original, non-cached simulation on records with remapped trial numbers.
            fresh = v.generate([replace(r,number=order.index(r.number)) if r.group in split[2] else r for r in rows],split)
            check(events==[[i,n,x] for (i,n),x in sorted(fresh.items())])
        yield order,events
    check(len(cache)==128)


def only_others(table):
    return [a-b for a,b in zip(table["first"],table["unseen"],strict=True)]


def one(events,col):
    # Use ordinary forward replay. Keep only the full roster here.
    whole,_,_ = g.replay(events,RULE,col,g.test)
    return whole


def summarize(out):
    checks = {}
    for group in ("all","unseen","others","repeat"):
        items = [v["shared"][group] for v in out.values()]
        x = {}
        for col,role in ((0,"requests"),(2,"takes"),(3,"correct"),(6,"value")):
            scores = [row[col] for row in items]
            x[role] = [min(scores),median(scores),max(scores)]
        checks[group] = x
    checks["passed"] = sum(v["passed"] for v in out.values())
    checks["positive"] = sum(v["shared"]["all"][6]>0 for v in out.values())
    checks["beats_local"] = sum(v["shared"]["all"][6]>v["local"]["all"][6] for v in out.values())
    return checks


def report(archive,tele):
    base = g.source()
    ref = json.loads((g.HERE/"order_guard.json").read_bytes())["results"]
    out = {"".join(map(str,order)):{k:g.empty()|{"domains":{}} for k in g.MODELS} for order in ORDERS}
    for domain,rows,split in u.recordset(archive,tele):
        for order,events in all_orders(rows,split,base[domain]):
            label = "".join(map(str,order))
            for col,name in enumerate(g.MODELS,2):
                s = one(events,col)
                x = out[label][name]
                x["domains"][domain] = s["all"][:8]
                for k,row in s.items():
                    g.add(x[k],row)
    for label,result in out.items():
        for name,z in result.items():
            check(z["all"][:2]==[756,5201])
            if label=="0123":
                for k,rv in ref[name][g.MAIN]["summary"].items():
                    check(z[k]==rv)
                for k,row in z["domains"].items():
                    check(row==ref[name][g.MAIN]["domains"][k][:8])
            z["others"] = only_others(z)
            for k in list(g.empty())+["others"]:
                z[k] = z[k][:8]
            check(z["all"]==[a+b+c for a,b,c in zip(z["unseen"],z["others"],z["repeat"],strict=True)])
        main = result["shared"]
        result["passed"] = (main["all"][6]>max(0,result["local"]["all"][6]) and main["unseen"][6]>=0
                            and all(row[6]>=0 for row in main["domains"].values()))
    return dict(orders=out,summary=summarize(out),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
