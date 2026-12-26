"""Whole-trajectory comparisons and independent clock summaries."""
from collections import Counter
import json
from statistics import median

from .lock import HERE
from .replay import FIELDS,MODES,STAGES
from .wire import LOSSES,POLICIES


def read(name):
    return json.loads((HERE/name).read_text())


def paths(data,mode,loss,policy):
    return [entry[mode]["paths"][loss][policy] for group in data["panels"].values() for entry in group]


def stages(rows,d):
    fields = list(zip(*(wave[d] for r in rows for wave in r["waves"]),strict=True))
    return {k:(max if k in ("longest","peak_link") else sum)(values)
            for k,values in zip(FIELDS,fields,strict=True)}


def compare(mine,ref):
    gains = [sum(r["fees"])-sum(v["fees"]) for r,v in zip(ref,mine,strict=True)]
    return dict(saved=sum(gains),low=min(gains),high=max(gains),win=sum(x>0 for x in gains),
                tie=gains.count(0),loss=sum(x<0 for x in gains))


def details(data,mode,loss,policy):
    rows = paths(data,mode,loss,policy)
    raw = paths(data,mode,loss,"raw")
    absolute = paths(data,mode,loss,"absolute")
    starts = [sum(sum(r["fees"]) for r in rows[i::8]) for i in range(8)]
    by_wave = [sum(v) for v in zip(*(r["fees"] for r in rows),strict=True)]
    counts = Counter(r["stop"][0] for r in rows)
    return dict(estimate=sum(starts),by_start=starts,by_wave=by_wave,stop=dict(counts),
                minimum=min(r["stop"][1] for r in rows),raw=compare(rows,raw),
                absolute=compare(rows,absolute),**{k:stages(rows,d) for d,k in enumerate(STAGES)})


def profile(clock,mode,loss,policy):
    rows = [entry[mode][loss][policy] for group in clock["panels"].values() for entry in group["roots"]]
    def path(row,axis):
        phases = [[stage[axis] for stage in wave] for wave in row]
        upload,direction,audit = map(sum,zip(*phases,strict=True))
        return upload,direction,audit,upload+direction
    d = {}
    for axis,name in enumerate(("wall","cpu")):
        per_path = [path(r,axis) for r in rows]
        meds = [round(median(t)/1e6,4) for t in zip(*per_path,strict=True)]
        d[name] = dict(zip((*STAGES,"audit","both"),meds,strict=True))
        d[name]["both_ns"] = sum(t[-1] for t in per_path)
    return d


if __name__=="__main__":
    data = read("results.json")
    for mode in MODES:
        for loss in LOSSES:
            for policy in POLICIES:
                print(mode,loss,policy,details(data,mode,loss,policy))
    for filename in ("timing.json","timing_repeat.json"):
        clock = read(filename)
        print(filename,{k:clock[k] for k in ("total","binding","projection")})
        for mode in MODES:
            for loss in LOSSES:
                for policy in POLICIES:
                    print(mode,loss,policy,profile(clock,mode,loss,policy))
