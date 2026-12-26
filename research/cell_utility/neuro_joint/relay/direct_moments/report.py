"""Summaries over identical frames and feasible full schedules only."""
from collections import Counter
import json
from statistics import median
import sys

from .codec import METHODS
from .lock import HERE
from .replay import CLOCKS,KINDS,STAGES


def frames(data,kind,mode):
    i = METHODS.index(mode)
    return [owner[i] for panel in data["panels"].values() for wave in panel["waves"]
            for owner in wave["frames"][kind]]


def expenses(data,kind,mode):
    panels = data["panels"].values()
    fixed = [v for panel in panels for v in panel["status"][kind][mode][:8]]
    common = [panel["status"][kind][mode][-1] for panel in panels]
    waves = [v for p in panels for v in p["waves"]]
    old = [bill for wave in waves for bill in wave["reference"]]
    proposals = [bill for wave in waves for bill in wave["bills"][kind][mode]]
    savings = [ref[3]-b[1] for ref,b in zip(old,proposals,strict=True)]
    inc = [ref[2]-b[1] for ref,b in zip(old,proposals,strict=True)]
    return dict(full=sum(v[0]==0 for v in fixed),common=sum(v[0]==0 for v in common),
                min_fixed=min(v[1] for v in fixed),min_common=min(v[1] for v in common),
                short=sum(v[2] for v in proposals),offered=sum(v[1] for v in proposals),
                first_fixed=Counter(v[0] for v in fixed if v[0]),
                first_common=Counter(v[0] for v in common if v[0]),
                reference=list(map(sum,zip(*old))),cover=sum(a>=0 for a in savings),
                worst=min(savings),delta=sum(savings),over_incremental=sum(a>=0 for a in inc),
                worst_increment=min(inc),net=sum(inc))


def profile(data,kind,mode):
    cases = frames(data,kind,mode)
    lengths = [k for k,_ in cases]
    deltas = [u[0]-v for u,v in zip(frames(data,kind,"legacy"),lengths,strict=True)]
    return dict(total=sum(lengths),low=min(lengths),median=median(lengths),peak=max(lengths),
                codes=Counter(v[1] for v in cases),wins=sum(t>0 for t in deltas),
                ties=deltas.count(0),losses=sum(t<0 for t in deltas),worst=min(deltas),
                saved=sum(deltas))


def trials(clock,kind,mode):
    idx = METHODS.index(mode)
    return [item[idx] for panel in clock["panels"].values() for wave in panel
            for item in wave["samples"][kind]]


def codec_times(clock,kind,mode,j):
    records = trials(clock,kind,mode)
    return [median(v[j]+v[4+j] for v in row) for row in records]


def threshold(data,clock,kind,mode,j):
    times = codec_times(clock,kind,mode,j)
    base = codec_times(clock,kind,"legacy",j)
    dt = sum(times)-sum(base)
    saved = profile(data,kind,mode)["saved"]
    ratio = 8.e3*saved/dt if dt>0 else None  # Mbit/s
    return dict(codec=round(sum(times)/1.e6,4),extra=round(dt/1.e6,4),
                slower=sum(x>y for x,y in zip(times,base,strict=True)),
                mbps=None if ratio is None else round(ratio,5))


def costs(clock,kind,mode,j):
    rows = trials(clock,kind,mode)
    stages = {s:sum(median(v[2*i+j] for v in t) for t in rows) for i,s in enumerate(STAGES)}
    stages["whole"] = sum(median(sum(v[j::2]) for v in t) for t in rows)
    stages["trials"] = sum(sum(v[j::2]) for t in rows for v in t)
    return {k:round(v/1.e6,4) for k,v in stages.items()}


def common(clock):
    waves = [wave for rows in clock["panels"].values() for wave in rows]
    result = {k:[sum(v) for v in zip(*(w[k] for w in waves),strict=True)] for k in waves[0] if k!="samples"}
    result.update({k:clock[k] for k in ("binding","projection","total")})
    return {k:[round(v/1.e6,3) for v in values] for k,values in result.items()}


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_text())
    for kind in KINDS:
        for mode in METHODS:
            print(kind,mode,profile(data,kind,mode))
            print(kind,mode,expenses(data,kind,mode))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        print(path,common(clock))
        for kind in KINDS:
            for j,tag in enumerate(CLOCKS):
                for m in METHODS:
                    print(kind,tag,m,costs(clock,kind,m,j),threshold(data,clock,kind,m,j))
