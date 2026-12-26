"""Charge actual client and peer placement of quote work at each matching assignment."""
from collections import Counter
import json
from statistics import median
import sys

from .lock import HERE
from .stream import ARMS


def bills(data):
    cases = [row for p in data["panels"].values() for row in p]
    for mode in ("client","peer"):
        frames = sum((Counter(row["evidence"][mode]["frames"]) for row in cases),Counter())
        balance = sum(row["evidence"][mode]["balance"] for row in cases)
        print(mode,frames,balance)
    print(sum((Counter(row["usage"]) for row in cases),Counter()))


def summarize(data):
    cases = [row for p in data["panels"].values() for row in p["roots"]]
    scores = {}
    for quote,kernel in ARMS:
        method = quote+"_"+kernel
        measures = []
        for case in cases:
            runs = case[method]
            result = {}
            for group in ("client","workers"):
                for k in runs[0][group]:
                    name = ("worker_" if group=="workers" else "")+k
                    result[name] = median(row[group][k] for row in runs)
            result["feedback_path"] = median(row["client"]["confirmed"]-row["client"]["predicted"]
                                                for row in runs)
            measures.append(result)
        scores[method] = measures
    return scores


def clock(data):
    values = summarize(data)
    print({k:round(data[k]/1.e9,5) for k in ("total","binding","projection")},data["cluster"])
    print("reference",sum(p["reference"] for p in data["panels"].values())/1.e9)
    for name,cases in values.items():
        print(name,{k:round(median(row[k] for row in cases)/1.e6,4) for k in cases[0]})
        if name.startswith("peer"):
            base = values[name.replace("peer","client")]
            for k in ("feedback_path","update","confirmed","worker_training_cpu","worker_cpu_inclusive"):
                ratio = [v[k]/b[k] for v,b in zip(cases,base,strict=True)]
                print(" ",k,sum(x<1 for x in ratio),round(median(ratio),5),round(max(ratio),5))


if __name__=="__main__":
    bills(json.loads((HERE/"results.json").read_text()))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(path)
        clock(json.loads((HERE/path).read_text()))
