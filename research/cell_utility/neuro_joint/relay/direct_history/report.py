"""Within-panel matched comparisons and complete costs of the original and matched schedules."""
from collections import Counter
import json
from statistics import mean,median
import sys

from .lock import HERE
from .system import PRIMARY


def contrast(first,second):
    return dict(wins=sum(a<b for a,b in zip(first,second,strict=True)),
                ties=sum(a==b for a,b in zip(first,second,strict=True)),
                losses=sum(a>b for a,b in zip(first,second,strict=True)),
                worst=max(a-b for a,b in zip(first,second,strict=True)))


def quality(panels,subset="later",metric="brier"):
    groups = list(panels)
    baseline = {arm:[p["controls"][subset]["scores"][arm][metric] for p in groups]
                for arm in groups[0]["controls"][subset]["scores"]}
    main = [p["variants"][PRIMARY][subset]["edited"][metric] for p in groups]
    results = {}
    for name in groups[0]["variants"]:
        shared,edited = ([p["variants"][name][subset][arm][metric] for p in groups]
                         for arm in ("shared","edited"))
        sign = 1 if metric=="brier" else -1
        pair = lambda a,b:contrast([sign*x for x in a],[sign*x for x in b])
        results[name] = dict(shared=mean(shared),edited=mean(edited),vs_shared=pair(edited,shared),
                             vs_primary=pair(edited,main),
                             controls={k:pair(edited,v) for k,v in baseline.items()})
    return results


def costs(panels,name):
    cases = [p["variants"][name] for p in panels]
    cost = Counter()
    for case in cases:
        cost.update(case["cost"])
    ledger = [r for case in cases for r in case["ledger"]]
    audit = [c["audit"] for c in cases]
    ranks = [v for v in audit if v["rank_min"] is not None]
    cost.update(steps=sum(r[-1] for r in ledger),credit=sum(r[0] for r in ledger),
                spent=sum(r[2] for r in ledger),unserved=sum(c["ledger"][-1][-2] for c in cases),
                final_steps=sum(c["ledger"][-1][-1] for c in cases),
                delayed=sum(r[-2] for r in ledger),balance=sum(c["ledger"][-1][3] for c in cases))
    return dict(cost=cost,equation=max(a["equation"] for a in audit),
                quantization=max(a["quantization"] for a in audit),
                rank_min=min((v["rank_min"] for v in ranks),default=None),
                rank_max=max((v["rank_max"] for v in ranks),default=None))


def elapsed(clock,name=PRIMARY):
    cases = [p[name] for p in clock["panels"].values()]
    labels = sorted(set().union(*cases))
    return {k:round(median(p.get(k,0) for p in cases)/1e6,5) for k in labels}


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_text())["panels"]
    panels = data.values()
    later = quality(panels)
    hit = quality(panels,metric="hit")
    all_rows = quality(panels,"all")
    for name,v in later.items():
        c = costs(panels,name)["cost"]
        print(name,*[round(value,6) for value in (v["shared"],v["edited"],hit[name]["edited"],
                                                   all_rows[name]["edited"])],
              c["spent"],c["steps"],c["unserved"],v["controls"]["personal"]["wins"],
              v["vs_shared"]["wins"],v["vs_primary"]["wins"])
    for name in ("first64_all_b4",PRIMARY,"first64_all_b32","first64_all_uncapped"):
        print(name,costs(panels,name))
    print(later[PRIMARY])
    for domain in ("airline","retail"):
        for order in ("forward","reverse"):
            group = [v for k,v in data.items() if k.startswith(domain) and k.endswith(order)]
            print(domain,order,quality(group)[PRIMARY])
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        print(path,clock["total"]/1e9,elapsed(clock))
