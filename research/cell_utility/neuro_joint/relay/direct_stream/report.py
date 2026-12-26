"""Per-stream totals. Treat orders and teacher pairs as overlapping, descriptive observations."""
from collections import Counter
import json
from pathlib import Path
from statistics import mean,median
import sys

from ..direct_socket.wire import METHODS
from .lock import HERE


def costs(records):
    panels = records["panels"]
    frames,operations = Counter(),Counter()
    for panel in panels.values():
        for v in panel["waves"]:
            frames.update(v["frames"])
            operations.update(v["by_operation"])
    repeats = len(METHODS)*(records["repeats"]+1)
    bills = [v["bill"] for p in panels.values() for v in p["waves"]]
    last = [p["waves"][-1]["bill"] for p in panels.values()]
    steps = sum(v["count"] for v in bills)
    return dict(frames=frames,operations=operations,training=sum(operations.values()),
                charged=sum(v["spent"] for v in bills),credit=sum(v["credit"] for v in bills),
                steps=steps,final_steps=sum(v["count"] for v in last),
                updating=sum(v["count"]>0 for v in bills),end_balance=sum(v["balance"] for v in last),
                executed_steps=steps*repeats,total=repeats*frames["total"]+sum(records["handshake"].values()))


def quality(frozen):
    groups = {}
    for k,p in frozen["panels"].items():
        domain = k.split("_")[0]
        order = k.split("_")[-1]
        for name in (domain,domain+"_"+order,"both"):
            groups.setdefault(name,[]).append(p)
    results = {}
    for k,panels in groups.items():
        record = {}
        for subset in ("all","later"):
            entries = [v[subset]["scores"] for v in panels]
            record[subset] = {}
            for name in ("distributed","flat","rate","central"):
                loss = [a[name]["brier"] for a in entries]
                hit = [a[name]["hit"] for a in entries]
                wins = sum(a["distributed"]["brier"]<x for a,x in zip(entries,loss,strict=True))
                record[subset][name] = [mean(loss),mean(hit),wins]
        results[k] = record
    return results


def report(clock):
    result = {k:clock[k]/1e9 for k in ("total","binding","projection")}
    items = clock["panels"].values()
    result["reference"] = sum(x["reference"] for x in items)/1e9
    result["cluster"] = {k:v/1e9 for k,v in clock["cluster"].items()}
    times = {}
    for name in METHODS:
        rows = []
        for panel in items:
            measured = []
            for run in panel["runs"][name][1:]:
                row = Counter()
                for r in run:
                    row.update({k:v for k,v in r.items() if k!="workers"})
                    for key in ("initial","updates","receipt","matrix","kernel"):
                        row["root_"+key] += r["workers"][0][key]
                    for key in ("training_cpu","kernel"):
                        row["sum_"+key] += sum(w[key] for w in r["workers"])
                measured.append(row)
            rows.append({k:median(m[k] for m in measured) for k in measured[0]})
        times[name] = rows
        result[name] = {k:round(median(r[k] for r in rows)/1e6,4) for k in rows[0]}
    for metric in ("confirmed","update"):
        result[metric] = {}
        for a,b in (("integer","inline"),("inline","c"),("integer","c")):
            ratios = [v[metric]/w[metric] for v,w in zip(times[a],times[b],strict=True)]
            result[metric][a+"/"+b] = [median(ratios),sum(t>1 for t in ratios)]
    return result


if __name__=="__main__":
    frozen = json.loads((HERE/"frozen.json").read_text())
    for name,p in frozen["panels"].items():
        print(name,p["all"]["tasks"],p["all"]["rows"],[w["bill"]["count"] for w in p["waves"]],
              [round(a["brier"],6) for a in p["later"]["scores"].values()])
    print(json.dumps(quality(frozen),indent=1))
    print(json.dumps(costs(json.loads((HERE/"results.json").read_text())),indent=1))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(json.dumps(report(json.loads((HERE/path).read_text())),indent=1))
