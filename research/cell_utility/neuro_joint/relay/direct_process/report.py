"""Per-case median of measured repeats, then median and paired counts across cases."""
from collections import Counter
import json
from statistics import median
import sys

from ..direct_projection.rectangles import METHODS
from .lock import HERE


def billing(data):
    frames,total = Counter(),Counter()
    usage = {k:Counter() for k in METHODS}
    for records in data["panels"].values():
        for r in records:
            frames.update(r["frames"])
            total.update({k:r[k] for k in ("takes","waves","terminal")})
            for key,counts in r["usage"].items():
                usage[key].update(counts)
    return dict(frames),dict(total),{k:dict(v) for k,v in usage.items()}


def paired(clock):
    result = {k:[] for k in METHODS}
    for name,v in clock["panels"].items():
        for root in v["roots"]:
            for method,runs in root.items():
                row = {}
                for group in ("client","workers"):
                    prefix = "" if group=="client" else "worker_"
                    for k in runs[0][group]:
                        row[prefix+k] = median(c[group][k] for c in runs)
                row["no_credit"] = median(c["client"]["confirmed"]-c["client"]["credit"] for c in runs)
                result[method].append(row)
    return result


def summary(clock):
    data = paired(clock)
    for method,cases in data.items():
        print(method,{k:round(median(v[k] for v in cases)/1.e6,4) for k in cases[0]})
        for k in ("update","confirmed","no_credit","worker_project","worker_training_cpu"):
            values = [row[k] for row in cases]
            paired_wins = {}
            for base,refs in data.items():
                if method==base:
                    continue
                ratios = [a/b[k] for a,b in zip(values,refs,strict=True)]
                paired_wins[base] = (sum(x<1. for x in ratios),round(median(ratios),4),round(max(ratios),4))
            print(" ",k,paired_wins)
    print({k:round(clock[k]/1.e9,6) for k in ("binding","projection","total")},clock["cluster"])
    print("reference",sum(p["reference"] for p in clock["panels"].values())/1.e9)


if __name__=="__main__":
    print(billing(json.loads((HERE/"results.json").read_text())))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(path)
        summary(json.loads((HERE/path).read_text()))
