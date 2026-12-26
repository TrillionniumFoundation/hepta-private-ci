"""All paired contrasts and costs. Each counterfactual is priced independently."""
from collections import Counter
import json
from statistics import mean,median
import sys

from ..direct_history.report import contrast
from .lock import HERE
from .run import MODES,PRIMARY


def costs(panels,name):
    cases = [p["variants"][name] for p in panels]
    bill = Counter()
    for case in cases:
        bill.update(case["cost"])
    steps = [r for c in cases for r in c["ledger"]]
    bill.update(credit=sum(r[0] for r in steps),spent=sum(r[2] for r in steps),
                backlog=sum(r[6] for r in steps),final_pending=sum(c["ledger"][-1][6] for c in cases),
                final_steps=sum(c["ledger"][-1][5] for c in cases),
                balance=sum(c["ledger"][-1][3] for c in cases))
    totals = {}
    used = [case for case in cases if case["audit"]]
    if used:
        for key in used[0]["audit"]:
            peak = max(v["audit"][key][1] for v in used)
            weighted = sum(v["audit"][key][0]*v["cost"]["updates"] for v in used)
            totals[key] = [weighted/bill["updates"],peak]
    return dict(cost=bill,audit=totals)


def quality(panels,subset="later",metric="brier"):
    group = list(panels)
    base = {arm:[p["controls"][subset]["scores"][arm][metric] for p in group]
            for arm in group[0]["controls"][subset]["scores"]}
    result = {}
    for name in group[0]["variants"]:
        columns,fmt,mode = name.split("_")
        def values(k,kind):
            return [p["variants"][k][subset][kind][metric] for p in group]
        shared,edited = values(name,"shared"),values(name,"edited")
        controls = {key:values("_".join((columns,fmt,key)),"edited") for key in MODES}
        controls["history"] = [p["controls"][columns][subset]["edited"][metric] for p in group]
        controls["shared"] = shared
        controls["primary"] = values(PRIMARY,"edited")
        controls.update(base)
        sign = 1 if metric=="brier" else -1
        result[name] = dict(shared=mean(shared),edited=mean(edited),
                            controls={k:contrast([sign*x for x in edited],[sign*x for x in v])
                                      for k,v in controls.items()})
    return result


def elapsed(clock,name=PRIMARY):
    rows = [p[name] for p in clock["panels"].values()]
    return {k:round(median(r.get(k,0) for r in rows)/1e6,4) for k in sorted(set().union(*rows))}


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_text())["panels"]
    panels = data.values()
    later,all_rows,hit = quality(panels),quality(panels,"all"),quality(panels,metric="hit")
    for name,v in later.items():
        bill = costs(panels,name)["cost"]
        print(name,*[round(value,6) for value in (v["shared"],v["edited"],hit[name]["edited"],
                                                   all_rows[name]["edited"])],
              bill["spent"],bill["updates"],bill["final_pending"],
              *[v["controls"][k]["wins"] for k in ("zeros","personal","central","shared")])
    print(later[PRIMARY])
    print(costs(panels,PRIMARY))
    for domain in ("airline","retail"):
        for order in ("forward","reverse"):
            group = [v for k,v in data.items() if k.startswith(domain) and k.endswith(order)]
            print(domain,order,quality(group)[PRIMARY]["edited"])
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        print(path,clock["total"]/1e9,elapsed(clock))
