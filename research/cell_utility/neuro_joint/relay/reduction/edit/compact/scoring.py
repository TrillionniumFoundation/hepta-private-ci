"""Test numerical equivalence, pricing and predictive losses separately."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ....corpus import load
from ....fit import SEEDS,stamp
from ....model import check
from ....scoring import metrics
from ...fit import extract
from ...scoring import serialized
from ..adapt import STAGES
from ..fit import inputs
from .fit import HERE,previous_fit,signature
from .update import ARMS,DIM,features


def trial(data,p,hi,seed,archive,previous):
    design = {}
    for name in DIM:
        design[name],baseline = features(data.x,p,hi,name)
    rows,summary,checks = {},{},{}
    def predict(method,stage):
        a = design["diagonal" if method=="matched" else method]
        return np.clip(baseline+a@archive[f"{seed}_{method}_{stage}"],0.,1.)
    for stage in STAGES:
        q = {k:predict(k,stage) for k in (*DIM,"matched")}
        tree = extract(archive,seed,"full_"+stage)
        q["full"] = serialized(data.x,tree)[0]
        q["baseline"] = baseline
        q["original"] = np.clip(baseline+design["paired"]@previous[f"{seed}_pair_{stage}"],0.,1.)
        checks["legacy_"+stage] = float(np.abs(q["paired"]-q["original"]).max())
        if stage=="removed":
            for k in DIM:
                checks[k] = float(np.abs(predict(k,"clean")-q[k]).max())
        rows[stage],summary[stage] = {},{}
        for k,v in q.items():
            rows[stage][k],summary[stage][k] = metrics(data,v)
    return rows,summary,checks


def comparisons(rows):
    pairs = [(s,k) for s in STAGES for k in rows[s] if k!="diagonal"]
    d = np.stack([rows[s]["diagonal"]-rows[s][k] for s,k in pairs],axis=1)
    rng = np.random.default_rng(2412892)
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


def gates(paired,checks):
    t = paired["complete"]
    return dict(improved=t["baseline"]["brier"][0]<=-.001,
                original=t["original"]["brier"][2]<.0005,
                matched=t["matched"]["brier"][2]<.0005,
                full=t["full"]["brier"][2]<.001,
                numerics=max(max(s.values()) for s in checks.values())<1e-8)


def speed(t):
    rows = [item for s in SEEDS for item in t[str(s)]]
    summary = {}
    for field in ("cpu","wall"):
        leaders = {}
        for name in ARMS:
            leaders[name] = {kind:float(np.median([row[name][kind][field] for row in rows]))
                             for kind in rows[0][name]}
        summary[field] = leaders
    summary["wins"] = {field:{k:sum(r["diagonal"]["charged"][field]<r[k]["charged"][field]
                                     for r in rows) for k in ("full","matched")}
                       for field in ("cpu","wall")}
    summary["passed"] = all(summary[f]["diagonal"]["charged"]<summary[f][k]["charged"]
                            for f in ("cpu","wall") for k in ("full","matched"))
    return summary


def evaluate(repo,relay,prior,edit,folder):
    folder = Path(folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(frozen["program"]==signature(),"program changed")
    old,saved,constants = inputs(relay,prior)
    previous = previous_fit(edit)
    reference = json.loads((HERE.parent/"results.json").read_text())
    with np.load(folder/"updates.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==frozen["stamp"] and old["inputs"]==frozen["inputs"],"weights")
    now = perf_counter()
    data = load(repo,"test")
    check(reference["corpus"]==data.meta and not np.intersect1d(data.histories,saved["histories"]).size,
          "corpus")
    timing = dict(read=perf_counter()-now)
    trials,records,checks = [],{},{}
    for seed in SEEDS:
        key = str(seed)
        start = perf_counter()
        p = {k:v.astype(float) for k,v in extract(saved,seed,"mlp").items()}
        x,records[key],checks[key] = trial(data,p,constants[key+"_limits"],seed,archive,previous)
        trials.append(x)
        timing[key] = perf_counter()-start
        for s in STAGES:
            for k,v in (("baseline","baseline"),("full","tree"),("original","pair")):
                check(records[key][s][k]==reference["seeds"][key][s][v],"old score drift")
    summary = {}
    mean = {}
    for stage in STAGES:
        mean[stage],summary[stage] = {},{}
        for name in x[stage]:
            mean[stage][name] = np.mean([s[stage][name] for s in trials],axis=0)
            summary[stage][name] = {k:np.mean([s[stage][name][k] for s in records.values()],axis=0).tolist()
                                    for k in ("brier","hit","halves","balanced")}
    start = perf_counter()
    paired = comparisons(mean)
    timing["bootstrap"] = perf_counter()-start
    timing["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(timing,sort_keys=True,indent=1))
    measured = json.loads((folder/"train.json").read_text())
    (folder/"median.json").write_text(json.dumps(speed(measured),sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],corpus=data.meta,seeds=records,summary=summary,paired=paired,
                checks=checks,gates=gates(paired,checks))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
