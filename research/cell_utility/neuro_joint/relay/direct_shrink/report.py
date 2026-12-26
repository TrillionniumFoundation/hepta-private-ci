"""Root-specific and worst-rotation descriptive contrasts on reused task panels."""
from collections import Counter
import json
from statistics import mean,median
import sys

from ..direct_history.report import contrast
from .lock import HERE
from .metric import MODES,PRIMARY
from .schedule import REGIMES


def pairs(panels,regime):
    return [(panel,root) for panel in panels for root in panel[regime]]


def quality(panels,regime,subset="later",field="brier",kind="edited"):
    group = list(panels)
    all_pairs = pairs(group,regime)
    refs = {key:[p["controls"][subset][key][field] for p,_ in all_pairs]
            for key in group[0]["controls"][subset]}
    methods = {k:[r["methods"][k][subset][kind][field] for _,r in all_pairs] for k in MODES}
    results = {}
    for name,values in methods.items():
        sign = 1 if field=="brier" else -1
        comp = {k:contrast([sign*a for a in values],[sign*b for b in v])
                for k,v in {**refs,**methods}.items()}
        per_root = [mean(values[i::8]) for i in range(8)]
        worst = [max(sign*x for x in values[i:i+8])*sign for i in range(0,len(values),8)]
        results[name] = dict(average=mean(values),per_root=per_root,
                             worst_root=sign*max(sign*x for x in per_root),
                             worst=mean(worst),compare=comp)
    return results


def costs(panels,regime):
    total = Counter()
    roots = [Counter() for _ in range(8)]
    for panel in panels:
        for i,case in enumerate(panel[regime]):
            c = Counter(case["cost"])
            ledger = case["ledger"]
            c.update(credit=sum(v[0] for v in ledger),paid=sum(v[2] for v in ledger),
                     actual_balance=ledger[-1][3],virtual_balance=ledger[-1][4],
                     active=sum(v[5] for v in ledger),stale=sum(1-v[5] for v in ledger),
                     delayed=sum(v[6] for v in ledger),final_steps=ledger[-1][5],
                     final_pending=ledger[-1][6])
            roots[i].update(c)
            total.update(c)
    return total,roots


def audit(panels,regime,mode):
    entries = [(case["methods"][mode]["audit"],sum(v[5] for v in case["ledger"]))
               for _,case in pairs(panels,regime) if case["methods"][mode]["audit"]]
    if not entries:
        return {}
    return {key:[sum(v[key][0]*n for v,n in entries)/sum(n for _,n in entries),
                 max(v[key][1] for v,_ in entries)] for key in entries[0][0]}


def elapsed(clock,regime,mode):
    records = []
    for panel in clock["panels"].values():
        for case in panel[regime]["roots"]:
            values = dict(case["methods"][mode],pricing=case["pricing"])
            values["path"] = sum(t for k,t in values.items() if k!="audit")
            records.append(values)
    return {k:round(median(v.get(k,0) for v in records)/1e6,4)
            for k in sorted(set().union(*records))}


if __name__=="__main__":
    groups = json.loads((HERE/"results.json").read_text())["panels"]
    panels = groups.values()
    for regime in REGIMES:
        print(regime)
        total,roots = costs(panels,regime)
        print(total)
        print([(r["active"],r["paid"],r["credit"]) for r in roots])
        edited = quality(panels,regime)
        shared = quality(panels,regime,kind="shared")
        hits = quality(panels,regime,field="hit")
        all_waves = quality(panels,regime,subset="all")
        for mode,v in edited.items():
            print(mode,*[round(value,6) for value in (shared[mode]["average"],v["average"],
                  hits[mode]["average"],all_waves[mode]["average"],v["worst_root"],v["worst"])],
                  [round(x,6) for x in v["per_root"]],audit(panels,regime,mode))
        print(edited[PRIMARY]["compare"])
        for domain in ("airline","retail"):
            for order in ("forward","reverse"):
                group = [v for k,v in groups.items() if k.startswith(domain) and k.endswith(order)]
                print(domain,order,quality(group,regime)[PRIMARY]["average"])
    for filename in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/filename).read_text())
        print(filename,clock["total"]/1.e9,elapsed(clock,"natural",PRIMARY),
              elapsed(clock,"natural","diagonal"))
