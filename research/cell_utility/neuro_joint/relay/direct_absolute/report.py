"""Paired measurements of actual local I/O and a separate serial break-even model."""
from collections import Counter
import json
from statistics import median

from .lock import HERE
from .replay import METHODS,MODES,STAGES


def read(file):
    return json.loads((HERE/file).read_text())


def bytes_per_path(data,mode,policy):
    costs = []
    for group in data["panels"].values():
        for entry in group:
            row = Counter()
            for wave in entry[mode]["waves"]:
                up,down = wave["fees"][policy]
                row.update(upload=sum(up),direction=sum(down),total=sum(up)+sum(down)+840)
            costs.append(row)
    return costs


def comparison(data,mode):
    old = bytes_per_path(data,mode,"raw")
    new = bytes_per_path(data,mode,"absolute")
    saved = [r["total"]-s["total"] for r,s in zip(old,new,strict=True)]
    return dict(raw=dict(sum(old,Counter())),absolute=dict(sum(new,Counter())),saved=sum(saved),
                minimum=min(saved),maximum=max(saved),starts=[sum(saved[i::8]) for i in range(8)])


def trial(samples,axis):
    result = Counter()
    stages = [values[axis::2] for values in samples]
    for d,direction in enumerate(("upload","direction")):
        for name,value in zip(STAGES,stages[d],strict=True):
            result[direction+"_"+name] = value
            result[name] += value
    result["codec"] = result["encode"]+result["decode"]
    result["service"] = result["codec"]+result["transfer"]
    result["all"] = result["service"]+result["verify"]
    return result


def profile(clock,mode,method,axis):
    costs = []
    for group in clock["panels"].values():
        for entry in group["roots"]:
            path = Counter()
            for wave in entry[mode]:
                rows = [trial(r,axis) for r in wave["trials"][method]]
                path.update({k:median(r[k] for r in rows) for k in rows[0]})
            costs.append(path)
    return costs


def contrast(rows,control,field):
    extra = [r[field]-c[field] for r,c in zip(rows,control,strict=True)]
    return dict(total_ns=sum(extra),median_ms=round(median(extra)/1e6,5),
                wins=sum(x<0 for x in extra),ties=extra.count(0),losses=sum(x>0 for x in extra))


def timings(data,clock,mode,axis):
    costs = {method:profile(clock,mode,method,axis) for method in METHODS}
    saved = comparison(data,mode)["saved"]
    measures = {}
    for method,rows in costs.items():
        medians = {k:round(median(v[k] for v in rows)/1e6,5) for k in rows[0]}
        figures = {k:contrast(rows,costs["raw"],k) for k in ("codec","service","all")}
        if method.endswith("_once"):
            ref = costs[method.replace("_once","_seven")]
            figures["reuse"] = contrast(rows,ref,"direction_encode")
        if method!="raw" and axis==1:
            ns = figures["codec"]["total_ns"]
            figures["threshold_mbps"] = round(8000*saved/ns,6) if ns>0 else "all positive rates"
        measures[method] = dict(median_ms=medians,**figures)
    return measures


if __name__=="__main__":
    data = read("results.json")
    for mode in MODES:
        print(mode,comparison(data,mode))
    for file in ("timing.json","timing_repeat.json"):
        clock = read(file)
        print(file,{k:v for k,v in clock.items() if k!="panels"})
        for mode in MODES:
            for axis,metric in enumerate(("wall","cpu")):
                for name,result in timings(data,clock,mode,axis).items():
                    print(mode,metric,name,result)
