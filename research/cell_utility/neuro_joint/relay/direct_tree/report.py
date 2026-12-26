"""All trajectory totals are full offers. Test the first misses independently."""
from collections import Counter
import json
from statistics import mean,median
import sys

from .lock import HERE
from .network import RANDOM,RULES,STAGES,amounts
from .replay import ARMS


def path(trajectory,root):
    balance = trajectory["stop"]
    rows = []
    pairs = set()
    load = Counter()
    changes = 0
    link_switches = 0
    previous = None
    for wave in trajectory["waves"]:
        active = set()
        for a,b,*cost in wave["edges"]:
            active.add(tuple(sorted((a,b))))
            load[a] += sum(cost)
            load[b] += sum(cost)
        changes += wave["order"]!=wave["next"]
        if previous is not None:
            link_switches += len(active-previous)
        previous = active
        pairs.update(active)
        rows.append(amounts(wave["edges"],root))
    result = {k:sum(v["stages"][i] for v in rows) for i,k in enumerate(STAGES)}
    result["bill"] = sum(result.values())
    result.update(up=result["history"]+result["reply"]+result["receipt"],
                  down=result["direction"]+result["install"],pairs=len(pairs),changes=changes,
                  links_added=link_switches,peak=max(load.values()),root=load[root],
                  peak_wave=max(v["peak"] for v in rows),critical=sum(v["critical"] for v in rows),
                  hops=sum(v["hops"] for v in rows),sum_history=sum(v["types"][0] for v in trajectory["waves"]),
                  sum_reply=sum(v["types"][1] for v in trajectory["waves"]),full=int(not balance[0]),
                  stop=balance[0],floor=balance[1])
    return result


def costs(data,arm):
    kinds = [arm] if not arm.startswith("random_") else [v+arm[6:] for v in RANDOM]
    output = []
    for group in data["panels"].values():
        for i,case in enumerate(group):
            values = [path(case["routes"][k],i) for k in kinds]
            output.append({name:mean(v[name] for v in values) for name in values[0]})
    return output


def summary(cases):
    total = {field:sum(row[field] for row in cases) for field in
             (*STAGES,"up","down","bill","full","links_added","changes","sum_history","sum_reply")}
    for key in ("root","peak","peak_wave","critical","hops","pairs"):
        total[key] = mean(row[key] for row in cases)
        total[key+"_max"] = max(row[key] for row in cases)
    total["floor"] = min(row["floor"] for row in cases)
    total["first"] = Counter(row["stop"] for row in cases if row["stop"])
    return total


def compare(a,b):
    stats = {}
    for k in ("root","peak","bill","critical","history","reply"):
        d = [y[k]-x[k] for x,y in zip(a,b,strict=True)]
        stats[k] = [sum(v>0 for v in d),d.count(0),sum(v<0 for v in d),mean(d),min(d),max(d)]
    return stats


def timings(timing):
    print("whole",{k:[round(v/1.e9,4) for v in timing[k]] for k in ("total","binding","projection")})
    print("shared",{k:sum(p[k] for p in timing["panels"].values())/1.e9 for k in ("preparation","audit")})
    for arm in ARMS:
        values = [v[arm]/1.e6 for p in timing["panels"].values() for v in p["roots"]]
        print(arm,median(values),sum(values))


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_text())
    series = {k:costs(data,k) for k in (*ARMS,*["random_"+r for r in RULES])}
    for mode,cases in series.items():
        print(mode,summary(cases))
    for ref in ("star","sorted_both","short_both","random_both"):
        print("long_both",ref,compare(series["long_both"],series[ref]))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(path)
        timings(json.loads((HERE/path).read_text()))
