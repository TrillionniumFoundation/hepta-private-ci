"""Hold deployment format fixed for residual heads. Measure restoration and paired costs."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS,stamp
from ..model import check
from ..scoring import metrics
from ..reduction.fit import extract
from ..reduction.scoring import serialized
from ..reduction.edit.adapt import STAGES
from ..reduction.edit.compact.fit import HERE as PRIOR
from ..reduction.edit.compact.update import features
from .fit import packet_diff
from .lock import bind
from .native import HERE,Native
from .update import ARMS


def trial(native,data,p,hi,seed,archive):
    z,q = native.features(data.x,p,hi)
    old,reference = features(data.x,p,hi,"paired")
    logs = dict(packet_mismatches=packet_diff(native,data.x,p,hi),
                feature_max=float(np.max(np.abs(z-old))),base_max=float(np.max(np.abs(q-reference))))
    def predict(method,stage):
        beta = archive[f"{seed}_{method}_{stage}"]
        y = reference+old@beta if method=="paired" else q+z@beta
        return np.clip(y,0.,1.)
    rows,summary = {},{}
    for stage in STAGES:
        values = {name:predict(name,stage) for name in ("mixed","matched","paired")}
        for name in ("full","native_bp"):
            tree = extract(archive,seed,name+"_"+stage)
            values[name] = serialized(data.x,tree)[0]
        values["baseline"] = reference
        logs[stage] = dict(ridge=float(np.abs(values["mixed"]-values["paired"]).max()),
                           bp=float(np.abs(values["native_bp"]-values["full"]).max()))
        if stage=="removed":
            logs["subtraction"] = {k:float(np.abs(predict(k,"rebuilt")-values[k]).max())
                                   for k in ("mixed","paired")}
        rows[stage],summary[stage] = {},{}
        for k,v in values.items():
            rows[stage][k],summary[stage][k] = metrics(data,v)
    return rows,summary,logs


def comparisons(rows):
    pairs = [(stage,k) for stage in STAGES for k in rows[stage] if k!="mixed"]
    d = np.stack([rows[s]["mixed"]-rows[s][k] for s,k in pairs],axis=1)
    rng = np.random.default_rng(2412894)
    n = len(d)
    samples = np.empty((4000,len(pairs),2))
    for j in range(0,len(samples),32):
        draw = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(v,minlength=n) for v in draw])
        samples[j:j+32] = (counts@d.reshape(n,-1)).reshape(32,len(pairs),2)/n
    out = {s:{} for s in STAGES}
    for j,(s,k) in enumerate(pairs):
        out[s][k] = {tag:[float(d[:,j,i].mean()),*np.quantile(samples[:,j,i],[.025,.975]).tolist()]
                     for i,tag in enumerate(("brier","hit"))}
    return out


def speed(clock):
    rows = [row for seed in SEEDS for row in clock[str(seed)]]
    out = {}
    for field in ("cpu","wall"):
        summary = {}
        for name in ARMS:
            summary[name] = {k:float(np.median([v[name][k][field] for v in rows]))
                             for k in rows[0][name]}
        compare = {}
        for name in ARMS[1:]:
            compare[name] = {}
            for stage in ("charged","combined"):
                wins = sum(r["mixed"][stage][field]<r[name][stage][field] for r in rows)
                quicker = summary["mixed"][stage]<summary[name][stage]
                compare[name][stage] = dict(wins=wins,passed=bool(wins>=7 and quicker))
        out[field] = dict(median=summary,compare=compare)
    return out


def gates(paired,checks,train):
    test = paired["complete"]
    return dict(improved=test["baseline"]["brier"][0]<=-.001,
                reference=abs(test["paired"]["brier"][0])<=.00005,
                predictions=all(row[s]["ridge"]<.001 for row in checks.values() for s in STAGES),
                packets=all(not row["packet_mismatches"] for row in (*checks.values(),*train.values())),
                rebuild=all(row["subtraction"]["mixed"]<1e-7 for row in checks.values()))


def evaluate(repo,relay,reduction,compact,folder):
    folder = Path(folder)
    lock,base,saved,constants,_ = bind(relay,reduction,compact)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(lock==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    with np.load(folder/"updates.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==frozen["stamp"] and base["inputs"]==frozen["inputs"],"weights")
    old = json.loads((PRIOR/"results.json").read_text())
    start = perf_counter()
    data = load(repo,"test")
    check(old["corpus"]==data.meta and not np.intersect1d(data.histories,saved["histories"]).size,
          "corpus")
    native = Native()
    timing = dict(read_compile=perf_counter()-start)
    records,checks,trials = {},{},[]
    for seed in SEEDS:
        start = perf_counter()
        s = str(seed)
        p = {k:np.ascontiguousarray(x,dtype=float) for k,x in extract(saved,seed,"mlp").items()}
        rows,records[s],checks[s] = trial(native,data,p,constants[s+"_limits"],seed,archive)
        trials.append(rows)
        timing[s] = perf_counter()-start
        for stage in STAGES:
            for name in ("baseline","paired","full"):
                check(records[s][stage][name]==old["seeds"][s][stage][name],"old scores")
    summary,mean = {},{}
    for stage in STAGES:
        mean[stage],summary[stage] = {},{}
        for name in rows[stage]:
            mean[stage][name] = np.mean([t[stage][name] for t in trials],axis=0)
            summary[stage][name] = {k:np.mean([v[stage][name][k] for v in records.values()],axis=0).tolist()
                                    for k in ("brier","hit","halves","balanced")}
    start = perf_counter()
    paired = comparisons(mean)
    timing["bootstrap"] = perf_counter()-start
    timing["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    measured = json.loads((folder/"train.json").read_text())
    timing.update(train=measured,speed=speed(measured))
    (folder/"timing.json").write_text(json.dumps(timing,sort_keys=True,indent=1,allow_nan=False))
    return dict(stamp=frozen["stamp"],corpus=data.meta,seeds=records,summary=summary,paired=paired,
                checks=checks,gates=gates(paired,checks,frozen["checks"]))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
