"""Summarize paired marginal CPU and wall costs from the declared training schedule."""
from fractions import Fraction as Q
import json
from statistics import median

import reuse as r
from reuse import check,l


def amortized(paid,increment,alternative):
    # Strict comparison, integer number of future adaptations at the measured unit costs.
    delta = alternative-increment
    return None if delta<=0 else int(paid//delta)+1


def compute(turns):
    primary,adapt = r.locks()
    check(len(turns)==6,"round count")
    def pair(times):
        check(len(times)==2 and all(type(x) is int and x>0 for x in times),"positive ns")
        return times
    def summarize(trials):
        return [str(Q(int(2*median(values)),2)) for values in zip(*trials,strict=True)]
    parent = []
    for j,(v,shift) in enumerate(zip(turns,(0,4,2,6,1,5),strict=True)):
        check(v["turn"]==j and v["order"]==list(r.METHODS[shift:]+r.METHODS[:shift]),"schedule")
        check(v["groups"].keys()==primary.keys(),"all parents")
        groups = v["groups"]
        for key,entry in groups.items():
            check(set(entry["children"])==set(map(str,r.SIZES)),"sizes")
            for n,cases in entry["children"].items():
                check(cases.keys()==adapt[key+"/"+n]["paths"].keys(),"timed children")
        parent.append(list(map(sum,zip(*(pair(g["parent"]) for g in groups.values()),strict=True))))
    cost = summarize(parent)
    by_size = {}
    for size in map(str,r.SIZES):
        counts = {}
        for k in r.METHODS:
            summed = [list(map(sum,zip(*(pair(g["children"][size][k]) for g in v["groups"].values()),
                                      strict=True))) for v in turns]
            counts[k] = summarize(summed)
        minimum = {f"{k}/{v}":[amortized(Q(cost[j]),Q(counts[k][j]),Q(counts[v][j])) for j in (0,1)]
                   for k in ("hidden","skip","warm","copy") for v in ("fresh","raw")}
        by_size[size] = dict(cost=counts,minimum=minimum)
    return dict(parent=cost,groups=by_size)


if __name__=="__main__":
    clocks = json.loads((l.HERE/"reuse_clock.json").read_bytes())
    print(json.dumps(compute(clocks["data"]),sort_keys=True,separators=(",",":")))
