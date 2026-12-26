"""Descriptive timing summaries for matched panels. No significance or throughput model."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys


HERE = Path(__file__).resolve().parent


def flat(item):
    return {**{k:v for k,v in item.items() if k!="stages"},**item["stages"]}


def report(log):
    out = {}
    for phase,tag in (("cold","standalone"),("reused","training")):
        times = {}
        clocks = {}
        for name in next(iter(log["panels"].values())):
            panels = []
            all_rows = []
            for arm in log["panels"].values():
                rows = [flat(pair[phase]) for pair in arm[name]["pairs"]]
                all_rows.extend(rows)
                panels.append({k:median(r[k] for r in rows) for k in rows[0]})
            times[name] = [v[tag] for v in panels]
            clocks[name] = dict(total_ms=sum(r[tag] for r in all_rows)/1e6,
                                median_ms={k:median(p[k] for p in panels)/1e6 for k in panels[0]})
        ratios = {}
        for a,b in (("integer","hia"),("integer","c"),("hia","c")):
            r = [x/y for x,y in zip(times[a],times[b],strict=True)]
            ratios[a+"_over_"+b] = dict(median=median(r),low=min(r),high=max(r),
                                        faster_second=sum(v>1 for v in r))
        out[phase] = dict(clocks=clocks,ratios=ratios)
    return dict(setup=log["setup"],total_s=log["total"]/1e9,binding_s=log["binding"]/1e9,
                projection_s=log["projection"]/1e9,**out)


def counts(results):
    total = Counter()
    for arm in results["panels"].values():
        native = arm["methods"]["hia"]
        total.update(native["cost"])
        total.update(residuals=native["residuals"],gradients=native["gradients"])
        total.update({k:arm[k] for k in ("spent","cap","steps","accepted")})
    return dict(total)


if __name__=="__main__":
    print(json.dumps(counts(json.loads((HERE/"results.json").read_text())),indent=1))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(json.dumps(report(json.loads((HERE/path).read_text())),indent=1))
