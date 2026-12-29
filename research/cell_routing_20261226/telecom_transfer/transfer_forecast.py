"""Task-delayed aggregation of causal next-step probabilities."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from transfer_input import (Counts,HERE,NAMES,PLAN,TARGET,check,donors,stream,train)

COMPONENTS = ("local", "airline", "retail", "both")
PREDICTORS = (*COMPONENTS,"role","adaptive","omit_airline","omit_retail")
METRICS = ("logloss","brier","error")
START = (0.5,1/6,1/6,1/6)
MASKS = ((0,1,2,3),(0,2),(0,1))


def wire(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)


def clip(x):
    return max(1/128,min(127/128,x))


def forecast(local, source, key):
    p = 0.5
    for depth in range(6):
        node = key[:depth]
        n = source.total[node]
        scaling = 16/n if n>16 else 1
        p = (local.calls[node]+scaling*source.calls[node]+8*p)/(
             local.total[node]+scaling*n+8)
        if depth == 1:
            role = clip(p)
    return clip(p),role


def metrics(rows):
    check(rows,"nonempty")
    return [math.fsum(row)/len(rows) for row in zip(*rows,strict=True)]


def losses(prob,y):
    return -math.log(prob if y else 1-prob), (prob-y)**2, int((prob>=.5)!=bool(y))


def normalize(logs, mask):
    center = max(logs[i] for i in mask)
    w = [math.exp(x-center) if i in mask else 0 for i,x in enumerate(logs)]
    return [x/math.fsum(w) for x in w]


def weighted(weights,values):
    return math.fsum(a*b for a,b in zip(weights,values,strict=True))


def step(local,sources,records,weights):
    rows = [[] for _ in PREDICTORS]
    cache = {}
    for key,y in records:
        if key not in cache:
            pairs = [forecast(local,prior,key) for prior in sources]
            base = [x[0] for x in pairs]
            cache[key] = (*base,pairs[0][1],*(weighted(w,base) for w in weights))
        for dest,p in zip(rows,cache[key],strict=True):
            dest.append(losses(p,y))
    return [metrics(row) for row in rows]


def run(tasks,sources):
    local = Counts()
    logs = [math.log(p) for p in START]
    trace = []
    total = 0.
    peak = -math.inf
    for ordinal,records in enumerate(tasks.values()):
        if not records:
            continue
        weights = [normalize(logs,mask) for mask in MASKS]
        grid = step(local,sources,records,weights)
        trace.append([ordinal,len(records),grid])
        total += grid[5][0]
        for i in range(4):
            logs[i] -= grid[i][0]
        peak = max(peak,total+max(logs))
        check(peak<=1e-9, "geometric inequality")
        # All four trials shared the same unmodified local state and mixture weights.
        local.add(records)
    check(trace and local.total[()] == sum(r[1] for r in trace),"state coverage")
    return trace,dict(final=normalize(logs,MASKS[0]), peak_minus_bound=peak,
                      weights=local.checkpoint(),states=len(local.total),
                      donors=[c.checkpoint() for c in sources])


def main(root,output):
    output.mkdir(mode=0o700)
    cells,sizes = train(root)
    panels = {}
    ids = None
    for t,name in enumerate(NAMES):
        tasks, dims = stream(root,TARGET,t)
        check(ids is None or ids == list(tasks),"same task order for four sources")
        ids = list(tasks)
        trace,info = run(tasks,donors(cells,t))
        content = wire(trace)+"\n"
        out = output/("transfer_"+name+".json")
        with out.open("x") as f:
            f.write(content)
        panels[name] = dict(dims=dims,info=info,bytes=len(content.encode()),
                            digest=sha256(out.read_bytes()).hexdigest())
        print(name,dims,"complete",flush=True)
    scripts = ["transfer_input.py","transfer_forecast.py","transfer_collect.py",
               "transfer_sources.json","transfer_score.py","TRANSFER_PLAN.md"]
    result = dict(plan=PLAN,donors=sizes,panels=panels,order=sha256(wire(ids).encode()).hexdigest(),
                  predictors=PREDICTORS,metrics=METRICS,external_consumption=False,settlement=False,
                  scripts={f:sha256((HERE/f).read_bytes()).hexdigest() for f in scripts})
    with (output/"transfer_run.json").open("x") as f:
        print(wire(result),file=f)


if __name__ == "__main__":
    main(*map(Path,sys.argv[1:]))
