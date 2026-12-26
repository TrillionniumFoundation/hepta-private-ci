"""Per-panel paired medians. Clocks are descriptive, not thresholds."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from .wire import METHODS


HERE = Path(__file__).resolve().parent


def costs(records):
    panels = records["panels"]
    frames,operations = Counter(),Counter()
    for v in panels.values():
        frames.update(v["frames"])
        operations.update(v["by_operation"])
    repeats = len(METHODS)*(records["repeats"]+1)
    steps = sum(v["steps"] for v in panels.values())
    return dict(frames=frames,operations=operations,training=sum(operations.values()),steps=steps,
                least_remainder=min(v["cap"]-sum(v["by_operation"].values()) for v in panels.values()),
                cap=sum(v["cap"] for v in panels.values()),executed_steps=steps*repeats,
                total=repeats*frames["total"]+sum(records["handshake"].values()))


def report(clock):
    result = {}
    for k in ("total","binding","projection"):
        result[k] = clock[k]/1e9
    items = clock["panels"].values()
    result["reference"] = sum(x["reference"] for x in items)/1e9
    result["cluster"] = {k:v/1e9 for k,v in clock["cluster"].items()}
    times = {}
    for name in METHODS:
        rows = []
        for panel in items:
            measured = []
            for r in panel["runs"][name][1:]:
                row = {k:v for k,v in r.items() if k!="workers"}
                for key in ("initial","updates","receipt","matrix","kernel"):
                    row["root_"+key] = r["workers"][0][key]
                for key in ("training_cpu","kernel"):
                    row["sum_"+key] = sum(w[key] for w in r["workers"])
                measured.append(row)
            rows.append({k:median(m[k] for m in measured) for k in measured[0]})
        times[name] = [r["confirmed"] for r in rows]
        result[name] = {k:round(median(r[k] for r in rows)/1e6,4) for k in rows[0]}
    for a,b in (("integer","inline"),("inline","c"),("integer","c")):
        ratios = [v/w for v,w in zip(times[a],times[b],strict=True)]
        result[a+"/"+b] = [median(ratios),sum(t>1 for t in ratios)]
    return result


if __name__=="__main__":
    print(json.dumps(costs(json.loads((HERE/"results.json").read_text())),indent=1))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(json.dumps(report(json.loads((HERE/path).read_text())),indent=1))
