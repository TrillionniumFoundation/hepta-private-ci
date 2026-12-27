"""Train from verified demonstration streams, never a guessed action on a failed step."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from time import perf_counter_ns as clock

import numpy as np

from desk_adjust import verify as calibration
from desk_cell import WIRING,bp,collect,design,direct,pick,spread
from desk_panel import ACTION,PANELS,TEACHERS,body,digest,episodes,require
from desk_trace import cardinality,summary,trace,verify

BASE = Path(__file__).resolve().parent
ORDER = list(range(768))
NAMES = [str(i) for i in range(1,8)]+["oracle"]
METHODS = ("learnt","known","opposite","blind","add","interaction","bp")


def streams(src,mode):
    p = Path(src)
    if mode=="raw":
        flags,tables = verify(p,json.loads((p/"desk_teachers.json").read_bytes()))
    else:
        flags,tables = calibration(p,json.loads((p/"desk_adjusted.json").read_bytes()))[mode]
    return flags,{k:t[:240] for k,t in tables.items()}


def accepted(paths,flags,tables,name):
    require(len(flags)==len(paths)==768 and name in NAMES,"training")
    for path,bits in zip(paths,flags,strict=True):
        require(max(path)<240,"held input")
        if name=="oracle":
            labels = [ACTION[j] for j in path]
        else:
            support = int(name)&bits
            if not support:
                yield None
                continue
            unique = {tuple(tables[k][j] for j in path) for i,k in enumerate(TEACHERS) if support>>i&1}
            require(len(unique)==1,"agreement")
            labels = list(next(iter(unique)))
        yield path,labels


def orders():
    yield "forward",ORDER
    yield "reverse",list(reversed(ORDER))
    for seed in range(8701,8709):
        yield str(seed),np.random.Generator(np.random.PCG64(seed)).permutation(768).tolist()


def describe(table):
    part = dict(cards=cardinality(table))
    for k in PANELS[1:]:
        report = summary(table,k)
        part[k] = {j:v for j,v in report.items() if j not in ("wins","transcript")}
    return part


def freeze(designs,paths,samples,repeat):
    phrase,route,views,profile = designs
    tick = clock()
    count,reward = collect(samples)
    times = {"stats":clock()-tick}
    games = {}
    prior = []
    for label,order in orders():
        if not repeat and label!="forward":
            break
        tick = clock()
        path,info = spread(phrase,route,samples,order)
        dt = clock()-tick
        games[label] = info
        if label=="forward":
            times["stream"] = dt
            for i,r,bank in path:
                prior.append(trace(bank.tolist(),paths[i]))
    rule = games["forward"]["chosen"]
    views = {**views,"learnt":phrase[route[rule]],"opposite":phrase[route[2]],"known":phrase[route[1]]}
    proposals = {}
    details = {}
    for key in METHODS:
        start = clock()
        score = bp(views["add"],count,reward) if key=="bp" else direct(views[key],count,reward)
        times[key] = clock()-start
        policy = pick(score).tolist()
        if key in ("add","blind"):
            bound = 30 if key=="add" else 20
            require(max(cardinality(policy))<=bound,"additive upper bound")
        details[key] = describe(policy)
        proposals[key] = "".join(map(str,policy))
    meta = dict(source=digest(samples),used=sum(t is not None for t in samples),examples=int(count.sum()),
                classes=reward.sum(axis=0).tolist(),decisions=digest(proposals),
                before=[sum(bool(t[3]) for t in prior),sum(len(t[2]) for t in prior)],
                prefix=digest(prior),learning=games,ns=times)
    return proposals,details,meta


def fit(src,mode):
    designs = design()
    paths = list(episodes("train"))
    flags,tables = streams(src,mode)
    models,records,metadata = {},{},{}
    for name in NAMES:
        samples = list(accepted(paths,flags,tables,name))
        actions,report,track = freeze(designs,paths,samples,name in ("7","oracle"))
        models[name],records[name],metadata[name] = actions,report,track
        print(mode,name,track["used"],track["learning"]["forward"]["errors"],
              [report["learnt"][k]["totals"][1] for k in PANELS[1:]],flush=True)
    values = lambda n,m:[records[n][m][k]["totals"][1] for k in PANELS[1:]]
    baseline = [values("7",k)[1] for k in ("blind","add")]+[values(k,"learnt")[1] for k in ("1","2","4")]
    state = metadata["7"]
    decisions = state["learning"]
    strict = values("7","learnt")[1]>max(baseline)
    novel = state["used"]>max(metadata[j]["used"] for j in ("3","5","6"))
    stable = all(r["chosen"]==1 and r["ties"]==1 for r in decisions.values())
    clean = all(row[1]>=before[1] for row,before in zip(records["7"]["learnt"]["novel"]["groups"],
                records["7"]["learnt"]["length"]["groups"],strict=True))
    notes = dict(method=mode,inputs=designs[-1],models=metadata,results=digest(records),
                 policies=digest(models),strict=strict,extra=novel,connection=stable,by_group=clean,
                 clear=strict and novel and stable and clean)
    return models,records,notes


if __name__=="__main__":
    src,mode,dest = sys.argv[1:]
    values = fit(src,mode)
    root = Path(dest)
    root.mkdir(mode=0o700)
    for name,table in zip(("policies","counts","learning"),values,strict=True):
        raw = body(table)+b"\n"
        (root/f"desk_{mode}_{name}.json").write_bytes(raw)
        print(name,len(raw),sha256(raw).hexdigest())
