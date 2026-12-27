"""Derive the next precommitted k from released periods only, with two independent starting rules."""
import json
import sys

from deferred_check import HERE,wire
from fremont_reference import YEARS,recorded
from scale_audit import check
from settle_split_check import digest

BLOCKS = [list(YEARS)[j:j+3] for j in range(0,len(YEARS),3)]
SEEDS = ("X","L1")
RANGE = range(4)
LOCK = "fremont_rank_lock.json"


def path(n):
    return f"fremont_rank_policy{n}.json"


def results(n):
    return f"fremont_rank_release{n}.json"


def add(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def wins(a,b):
    check(a[2]==b[2])
    return a[0]>=b[0] and a[1]<b[1]


def policies(rows):
    metrics = {}
    for start in SEEDS:
        def performance(index,r):
            name = r["programs"][start]["choices"][index]
            return r["scores"][name]
        metrics[start] = [add([performance(j,v) for v in rows]) for j in RANGE]
    return metrics


def advance(current,metrics):
    eligible = [k for k in RANGE if abs(k-current)==1 and
                all(wins(m[k],m[current]) for m in metrics.values())]
    def value(k):
        hits,loss,_ = add([v[k] for v in metrics.values()])
        return loss,-hits,k
    return (min(eligible,key=value) if eligible else current),eligible


def pick(lock,n,k):
    rows = {}
    for y in BLOCKS[n]:
        programs = {}
        for seed in SEEDS:
            entry = lock["years"][str(y)]["search"][seed]
            pool = entry["choices"]
            check(len(pool)==4 and entry["accepted"][0]==seed and set(pool)<=(set(entry["accepted"])))
            programs[seed] = dict(gepa=entry["gepa"],choices=pool,inherited=pool[k])
        rows[str(y)] = programs
    return rows


def freeze(n):
    check(type(n)==int and n in range(4))
    lock = recorded(LOCK)
    origin = digest(wire(lock))
    check(origin==digest((HERE/LOCK).read_bytes())==recorded("fremont_rank_verified.json")["book"])
    source = {s:digest((HERE/s).read_bytes()) for s in (
        "FREMONT_RANK_PLAN.md","fremont_rank_search.py","fremont_rank_score.py",
        "fremont_rank_stage.py","fremont_rank_daily.py","fremont_rank_review.py")}
    k,previous = 1,None
    for i in range(n+1):
        value = dict(block=i,k=k,origin=origin,code=source,previous=previous,years=pick(lock,i,k))
        if i==n:
            return value
        check(wire(value)==wire(recorded(path(i))))
        released = recorded(results(i))
        check(released["frozen"]==digest(wire(value)) and released["block"]==i)
        scores = released["years"]
        check({y:v["programs"] for y,v in scores.items()}==value["years"])
        metrics = policies(list(scores.values()))
        following,eligible = advance(k,metrics)
        previous = dict(prior=k,eligible=eligible,results=metrics,digest=digest(wire(released)))
        k = following


if __name__=="__main__":
    print(json.dumps(freeze(int(sys.argv[1])),sort_keys=True,indent=2))
