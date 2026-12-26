"""Task-equal comparisons and audit of every projected exchange."""
from collections import Counter
import json
from pathlib import Path
from statistics import mean,median
import sys

from ..direct_history.report import contrast
from .exchange import MODES,REGIMES
from .lock import HERE


def quality(panels,regime,subset="later",kind="shared",field="brier",other=None):
    pairs = [(p,i) for p in panels for i in range(8)]
    methods = {k:[p[regime][i]["methods"][k][subset][kind][field] for p,i in pairs] for k in MODES}
    refs = {key:[p["controls"][subset][key][field] for p,i in pairs] for key in
            ("central","personal","prior_lexical","local_zero","other","all_edit")}
    refs["previous"] = [p["original"][i]["methods"]["previous"][subset][kind][field] for p,i in pairs]
    if other is not None:
        refs["diagonal_guard"] = [p[regime][i]["methods"]["guard"][subset][kind][field]
                                  for p in other for i in range(8)]
    result = {}
    sign = 1 if field=="brier" else -1
    for key,v in {**methods,"previous":refs["previous"]}.items():
        by_root = [mean(v[j::8]) for j in range(8)]
        comp = {k:contrast([sign*x for x in v],[sign*x for x in q]) for k,q in {**methods,**refs}.items()}
        result[key] = dict(average=mean(v),worst=sign*max(sign*x for x in by_root),
                           roots=by_root,compare=comp)
    return result


def costs(panels,regime):
    cases = [r for p in panels for r in p[regime]]
    bills = [r for case in cases for r in case["ledger"]]
    c = Counter()
    for case in cases:
        c.update(case["cost"])
    c.update(active=sum(v[5] for v in bills),stale=sum(1-v[5] for v in bills),
             delayed_rows=sum(v[6] for v in bills),pending=sum(r["ledger"][-1][6] for r in cases),
             credit=sum(v[0] for v in bills),spent=sum(v[2] for v in bills),
             balance=sum(r["ledger"][-1][3] for r in cases),final_steps=sum(r["ledger"][-1][5] for r in cases))
    return c


def audit(panels,regime):
    steps = [event for p in panels for r in p[regime] for event in r["events"]]
    counts = {k:sum(v[k] for v in steps) for k in ("take","valid","missed","harm")}
    for name in ("fixed","joint","guard","minimum"):
        val = [v[name] for v in steps]
        counts[name] = dict(mean=mean(val),min=min(val),max=max(val),
                            worse=sum(v>0 for v in val),better=sum(v<0 for v in val))
    counts["largest_width"] = max(v["hi"]-v["lo"] for v in steps)
    return counts


def times(clock,regime,method):
    values = []
    for p in clock["panels"].values():
        for r in p[regime]["roots"]:
            row = {**r["base"],**r["methods"][method]}
            row["path"] = sum(v for k,v in row.items() if k!="audit")
            values.append(row)
    return {k:round(median(v.get(k,0) for v in values)/1.e6,5) for k in sorted(set().union(*values))}


def summary(data,previous=None):
    panels = data.values()
    print(costs(panels,"original"))
    for regime in REGIMES[1:]:
        print(regime,costs(panels,regime),audit(panels,regime))
        for kind in ("shared","edited"):
            later = quality(panels,regime,kind=kind,other=previous.values() if previous is not None else None)
            all_rows = quality(panels,regime,subset="all",kind=kind)
            hits = quality(panels,regime,kind=kind,field="hit")
            for name,v in later.items():
                print(kind,name,*[round(z,6) for z in (v["average"],hits[name]["average"],v["worst"],
                                                         all_rows[name]["average"])])
            print("guard",later["guard"])
            for domain in ("airline","retail"):
                for order in ("","forward","reverse"):
                    group = [p for k,p in data.items() if k.startswith(domain) and k.endswith(order)]
                    baseline = [p for k,p in previous.items() if k.startswith(domain)
                                and k.endswith(order)] if previous is not None else None
                    result = quality(group,regime,kind=kind,other=baseline)
                    guard = result["guard"]
                    print(domain,order,round(guard["average"],6),round(result["previous"]["average"],6),
                          {k:guard["compare"][k]["wins"] for k in
                           ("previous","central","unchanged","prior_lexical","diagonal_guard")
                           if k in guard["compare"]})


if __name__=="__main__":
    summary(json.loads((HERE/"results.json").read_text())["panels"])
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        print(path,clock["total"]/1.e9,times(clock,"natural","guard"),times(clock,"original","previous"))
