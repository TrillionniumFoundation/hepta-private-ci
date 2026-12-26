"""Summarize five-path paired timing and retained representations."""
from itertools import combinations
import json
from pathlib import Path
from statistics import median
import sys

from ..direct_native.report import flat


HERE = Path(__file__).resolve().parent


def compare(values):
    out = {}
    for a,b in combinations(values,2):
        ratios = [x/y for x,y in zip(values[a],values[b],strict=True)]
        out[a+"/"+b] = [round(median(ratios),5),sum(v>1 for v in ratios)]
    return out


def summary(path,methods):
    rows = json.loads((path/"results.json").read_text())["panels"]
    return dict(input_bytes=sum(p["source_bytes"] for p in rows.values()),
                extent=[min(p["min_owner"] for p in rows.values()),max(p["max_owner"] for p in rows.values())],
                matrix_bytes={k:sum(p["methods"][k]["matrix_bytes"] for p in rows.values()) for k in methods})


def report(path,methods):
    log = json.loads(path.read_text())
    out = dict(elapsed_s=log["total"]/1e9,binding_s=log["binding"]/1e9,projection_s=log["projection"]/1e9)
    for phase,main in (("cold","standalone"),("reused","training")):
        results,overall,cpu,kernel = {},{},{},{}
        for name in methods:
            arms = []
            for row in log["panels"].values():
                runs = [flat(pair[phase]) for pair in row[name]["pairs"]]
                arms.append({k:median(r[k] for r in runs) for k in runs[0]})
            results[name] = {k:round(median(t[k] for t in arms)/1e6,4) for k in arms[0]}
            overall[name] = [t[main] for t in arms]
            if "cpu_with_audit" in arms[0]:
                cpu[name] = [t["cpu_with_audit"] for t in arms]
            if "native" in arms[0]:
                kernel[name] = [t["native"] for t in arms]
        out[phase] = dict(median_ms=results,wall_ratio=compare(overall),
                          cpu_ratio=compare(cpu),kernel_ratio=compare(kernel))
    return out


def main(path,methods,args):
    print(json.dumps(summary(path,methods),indent=1))
    for f in args or ("timing.json","timing_repeat.json"):
        print(json.dumps(report(path/f,methods),indent=1))


if __name__=="__main__":
    from .bench import METHODS
    main(HERE,METHODS,sys.argv[1:])
