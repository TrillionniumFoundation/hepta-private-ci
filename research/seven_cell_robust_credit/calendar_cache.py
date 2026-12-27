"""Complete the fixed cache of deterministic loss queries and keep HIA's original admission rule."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from calendar_fit import current,memory
from calendar_grade import pay
from calendar_graph import features,rank
from calendar_method import ANCHOR,candidates,fit,mutate,pack
from calendar_numeric import Device
from calendar_select import policy
from deferred_check import wire
from fremont_reference import recorded
from hour_numeric import Kernel
from hour_search import NAMES,optimize
from retention_search import engine
from scale_audit import check
from settle_split_check import digest


def complete(rows,year,module,api):
    check(len(rows)==6 and all(len(v)==10 for v in rows))
    slots = {}
    requests = []
    def ask(name,key):
        index = NAMES.index(name)
        check(type(key)==int and 0<=key<10)
        requests.append((index,key))
        if (index,key) not in slots:
            slots[index,key] = rows[index][key]
        return slots[index,key]
    info,_ = optimize(module,year,NAMES[0],ask)
    n = len(slots)
    m = len(info["accepted"])
    check(len(requests)==info["calls"]==60+4*m and n==36+4*m)
    chosen = {name:[slots[NAMES.index(name),j] for j in range(10)] for name in info["accepted"]}
    old = policy(chosen,api)
    for i,name in enumerate(NAMES):
        for j in range(6,10):
            if (i,j) not in slots:
                ask(name,j)
    check(len(slots)==60 and len(requests)==84)
    # Use the same order of accepted proposals. New entries come last in index order.
    for i,name in enumerate(NAMES):
        if name not in chosen:
            chosen[name] = [slots[i,j] for j in range(10)]
    new = policy(chosen,api)
    def grade(name):
        loss = chosen[name]
        gain = [a-b for a,b in zip(rows[0],loss,strict=True)]
        first,last = sum(gain[:6]),sum(gain[6:])
        a,b = sum(rows[0][:6]),sum(rows[0][6:])
        if first<=0 or last<=0 or sum(x>0 for x in gain)<5:
            return (F(-1),0)
        return min(F(first,max(1,a)),F(last,max(1,b))),first+last
    best = max(chosen,key=grade)
    check(best==new)
    return dict(gepa=NAMES.index(info["best"]),old=NAMES.index(old),new=NAMES.index(new),
                trace=info["trace"],accepted=info["accepted"],original_requests=info["calls"],
                original_unique=n,extra=60-n,unique=60,requests=len(requests),
                all_queries=digest(wire(requests)),bill=digest(wire(rows)))


def build(year,program,original,trial,cache,api):
    mem,history = memory(year,original,trial)
    raw,_,_,stamp = current(year,trial)
    stage = recorded(f"calendar_stage{year}.json")
    check(stage["inputs"]==history and stage["ab"]==stamp)
    req = {k:v[0] for k,v in raw.items()}
    shared = {k:pack(rows,cache) for k,rows in req.items()}
    menu = dict(zip(NAMES,mutate(program),strict=True))
    fitted,_,moves = candidates(menu,mem,shared,api)
    for k,rows in req.items():
        item = features(rows)
        check(all(rank(item,fit(v,mem),v[3])==moves[tag][k] for tag,v in menu.items()))
    return dict(year=year,program=program,history=history,stage=digest(wire(stage)),models=fitted),mem


def decide(year,stamp,mem,trial,module,cache,api):
    r = recorded(f"calendar_release{year}.json")
    job = trial/str(year)/"job"
    def get(k):
        raw = (job/k).read_bytes()
        check(digest(raw)==r[k])
        return json.loads(raw)
    shown = get("shown")["requests"]
    prepared = {k:pack(req,cache) for k,req in shown.items()}
    menu = {k:v["code"] for k,v in stamp["models"].items()}
    model,_,action = candidates(menu,mem,prepared,api)
    for name,row in model.items():
        check(row["model"]==stamp["models"][name]["model"])
    truth = get("sealed")["answer"]
    dates = sorted({t[:10] for req in shown.values() for t,x in req})
    dates = {t:((i+1)*10-1)//len(dates) for i,t in enumerate(dates)}
    costs = []
    by = {}
    for name in NAMES:
        panel = [0]*10
        scores = {}
        for k,req in shown.items():
            s,b = pay(req,truth[k],action[name][k],dates)
            scores[k] = s
            for i,x in enumerate(b):
                panel[i] += x
        by[name] = dict(**stamp["models"][name],scores=scores,C=model[name]["positions"])
        costs.append(panel)
    log = complete(costs,year,module,api)
    if tuple(r["next"]["parent"])==tuple(stamp["program"]):
        check(log["trace"]==r["search"]["H"]["info"]["trace"] and log["old"]==r["index"]["H"])
    log.update(chosen=menu[NAMES[log["new"]]],current=stamp["program"],
               cost=sum(costs[0]),hits=sum(v[1] for v in by[NAMES[0]]["scores"].values()),
               actions=digest(wire(model)))
    return log


def draft(original,trial,gepa,hour,native):
    cache,api = Kernel(hour),Device(native)
    try:
        module = engine(gepa)
        carried = ANCHOR
        rows = []
        for y in range(2020,2025):
            stamp,mem = build(y,carried,original,trial,cache,api)
            row = decide(y,stamp,mem,trial,module,cache,api)
            rows.append(row)
            carried = tuple(row["chosen"])
        stage,_ = build(2025,carried,original,trial,cache,api)
        return dict(rows=rows,lock=stage,api=api.calls,archive=cache.calls)
    finally:
        cache.close()
        api.close()


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(draft(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
