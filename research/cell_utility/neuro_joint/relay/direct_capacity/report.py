"""Fluid transport sensitivity and the actual measured host decision overhead."""
from collections import Counter
import json
from statistics import mean,median
import sys

from .lock import HERE
from .policy import CAPACITIES,CLOCKED
from .replay import SCENARIOS


def records(data,index):
    return [p["cells"][index] for group in data["panels"].values() for p in group]


def crossing(data,k):
    values = [d/(5*k) for group in data["panels"].values() for p in group for d in
              p["thresholds"][CAPACITIES.index(k)]]
    return min(values),median(values),max(values),sum(v>0 for v in values)


def profile(data,index):
    k,b = SCENARIOS[index]
    rows = records(data,index)
    fields = ("star","tree","plain","sorted_plain")
    fixed = {key:mean(v["fixed"][j]/k for v in rows) for j,key in enumerate(fields)}
    def compare(values,reference):
        delta = [v-x for v,x in zip(values,reference,strict=True)]
        return [sum(d<0 for d in delta),delta.count(0),sum(d>0 for d in delta),max(delta)/k]
    route = [v["cost"] for v in rows]
    supports = Counter(s for v in rows for s in v["branches"])
    return dict(fixed,policy=mean(route)/k,oracle=mean(v["oracle"] for v in rows)/k,
                regret=mean(v["cost"]-v["oracle"] for v in rows)/k,
                bound=mean(v["bound"] for v in rows)/k,
                worst=max(v["cost"]-v["oracle"] for v in rows)/k,
                compared={key:compare(route,[v["fixed"][j] for v in rows]) for j,key in enumerate(fields)},
                tree_waves=sum(v["mask"].bit_count() for v in rows),
                changes=sum(((v["mask"]^(v["mask"]>>1))&7).bit_count() for v in rows),
                branches=dict(supports),fees=sum(v["fees"] for v in rows),
                failures=sum(v["stop"][0]>0 for v in rows),floor=min(v["stop"][1] for v in rows))


def times(data,clock,k,b,kind):
    choices = records(data,SCENARIOS.index((k,b)))
    selections = [r[f"{k}_{b}"] for group in clock["panels"].values() for r in group["roots"]]
    work = [[sum(median(v[j] for v in event[kind]) for event in row) for row in selections]
            for j in range(2)]
    # At 10 Mbit/s one equivalent byte is 800 ns.
    net = [c["cost"]*800/k for c in choices]
    times = [a+v for a,v in zip(net,work[0],strict=True)]
    return dict(host_ms=mean(work[0])/1.e6,cpu_ms=mean(work[1])/1.e6,median_ms=median(work[0])/1.e6,
                net_ms=mean(net)/1.e6,total_ms=mean(times)/1.e6,
                wins=[sum(a<c["fixed"][j]*800/k for a,c in zip(times,choices,strict=True))
                      for j in range(4)])


def shared(clock):
    def total(items):
        return [sum(column)/1.e9 for column in zip(*items,strict=True)]
    p = list(clock["panels"].values())
    return dict(total=total([clock["total"]]),binding=total([clock["binding"]]),
                projection=total([clock["projection"]]),preparation=total([g["prep"] for g in p]),
                boards=total([v for g in p for v in g["boards"]]),
                view_checks=total([v for g in p for v in g["views"]]))


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_text())
    for k in CAPACITIES:
        print("switch",k,crossing(data,k))
    for i,params in enumerate(SCENARIOS):
        print("schedule",params,profile(data,i))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        print(path,shared(clock))
        for k,b in CLOCKED:
            for strategy in ("eager","lazy"):
                print("host",k,b,strategy,times(data,clock,k,b,strategy))
