"""Presentation helpers. Durations in ms. Thresholds in Mbit/s."""
import json
from statistics import median
import sys

from ..direct_moments.replay import CLOCKS,KINDS,STAGES
from ..direct_moments.report import common
from .codec import METHODS,NATIVE
from .lock import HERE


def sizes(data,kind,m):
    return [row[METHODS.index(m)][0] for panel in data["panels"].values()
            for wave in panel["waves"] for row in wave["frames"][kind]]


def ledger(data,kind,m):
    panels = data["panels"].values()
    groups = [p["status"][kind][m] for p in panels]
    fixed = [entry for group in groups for entry in group[:8]]
    shared = [group[8] for group in groups]
    bills = [b for p in panels for wave in p["waves"] for b in wave["bills"][kind][m]]
    a = sizes(data,kind,m)
    profile = {}
    for old in ("legacy","pair"):
        diff = [x-y for x,y in zip(sizes(data,kind,old),a,strict=True)]
        profile[old] = [sum(d>0 for d in diff),diff.count(0),sum(d<0 for d in diff),min(diff),sum(diff)]
    return dict(low=min(a),med=median(a),high=max(a),total=sum(a),relative=profile,
                sums=list(map(sum,zip(*bills))),fixed=sum(v[0]==0 for v in fixed),
                floor=min(v[1] for v in fixed),common=sum(v[0]==0 for v in shared),
                common_floor=min(v[1] for v in shared))


def samples(clock,kind,m):
    return [row[METHODS.index(m)] for panel in clock["panels"].values()
            for w in panel for row in w["samples"][kind]]


def durations(clock,kind,m,j):
    rows = samples(clock,kind,m)
    times = {s:sum(median(v[j+2*i] for v in t) for t in rows) for i,s in enumerate(STAGES)}
    times["whole"] = sum(median(sum(v[j::2]) for v in t) for t in rows)
    times["codec"] = sum(median(v[j]+v[j+4] for v in t) for t in rows)
    times["actual"] = sum(sum(v[j::2]) for t in rows for v in t)
    return {k:round(v/1.e6,5) for k,v in times.items()}


def threshold(saved,difference_ns):
    if difference_ns==0 or saved==0:
        return "all" if saved>0 or difference_ns<0 else "none"
    if saved*difference_ns<0:
        return "all" if saved>0 else "none"
    return ("below" if saved>0 else "above",round(8.e3*saved/difference_ns,6))


def setup(clock,m,j):
    if m not in NATIVE:
        return 0
    cpu = clock["build"]["children_cpu"][m] if j else 0
    return cpu+sum(v[j] for v in clock["build"][m].values())


def compare(data,clock,kind,m,old,j):
    def values(method):
        return [median(v[j]+v[4+j] for v in row) for row in samples(clock,kind,method)]
    x,y = values(m),values(old)
    dt = sum(x)-sum(y)
    db = sum(sizes(data,kind,old))-sum(sizes(data,kind,m))
    cold = setup(clock,m,j)-setup(clock,old,j)
    return dict(slower=sum(a>b for a,b in zip(x,y,strict=True)),delta_ms=round(dt/1.e6,3),
                warm=threshold(db,dt),cold=threshold(db,dt+cold),
                batches_to_pay_setup=(cold//(-dt)+1 if dt<0 else None))


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_text())
    for kind in KINDS:
        for mode in METHODS:
            print(kind,mode,ledger(data,kind,mode))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        print(path,common(clock),clock["build"])
        for kind in KINDS:
            for j,tag in enumerate(CLOCKS):
                for m in METHODS:
                    print(kind,tag,m,durations(clock,kind,m,j))
                    for reference in ("legacy","pair"):
                        if m!=reference:
                            print(kind,tag,m,"vs",reference,compare(data,clock,kind,m,reference,j))
