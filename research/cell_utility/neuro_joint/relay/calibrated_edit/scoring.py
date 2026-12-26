"""Test only after fixing training outputs and both fits of the independent spectrum."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..reduction.fit import extract
from ..reduction.scoring import serialized
from ..reduction.edit.adapt import STAGES
from ..scoring import metrics
from .lock import HERE,bind
from .update import ARMS


def trial(native,data,seed,archive):
    s = str(seed)
    p = extract(archive,seed,"base")
    z,q = native.features(data.x,p,archive[s+"_limits"])
    def predict(name):
        return np.clip(q+z@archive[s+"_"+name],0.,1.)
    rows,summary = {},{}
    for stage in STAGES:
        values = {k:predict(k+"_"+stage) for k in ("calibrated","mixed","matched")}
        for name in ("full","native_bp"):
            values[name] = serialized(data.x,extract(archive,seed,name+"_"+stage))[0]
        values["baseline"] = q
        rows[stage],summary[stage] = {},{}
        for k,v in values.items():
            rows[stage][k],summary[stage][k] = metrics(data,v)
    deletion = {k:float(np.max(np.abs(predict(k+"_removed")-predict(k+"_rebuilt"))))
                for k in ("calibrated","mixed")}
    stress = {k:metrics(data,predict("stress_"+k))[1] for k in ("calibrated","empirical")}
    return rows,summary,deletion,stress


def comparisons(rows):
    pairs = [(stage,k) for stage in STAGES for k in rows[stage] if k!="calibrated"]
    d = np.stack([rows[s]["calibrated"]-rows[s][k] for s,k in pairs],axis=1)
    rng = np.random.default_rng(2412897)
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
            for key,control in (("charged","charged"),("cold","charged"),("combined","combined"),
                                ("cold_combined","combined"),("withdraw","withdraw"),
                                ("rebuild","rebuild"),("cold_rebuild","rebuild")):
                wins = sum(r["calibrated"][key][field]<r[name][control][field] for r in rows)
                quicker = summary["calibrated"][key]<summary[name][control]
                compare[name][key] = dict(wins=wins,passed=bool(wins>=7 and quicker))
        out[field] = dict(median=summary,compare=compare)
    return out


def gates(paired,checks):
    complete = paired["complete"]
    return dict(improved=complete["baseline"]["brier"][0]<=-.001,
                gap=complete["mixed"]["brier"][0]<=.0005,
                rebuild=all(row["calibrated"]<1e-7 for row in checks.values()))


def evaluate(repo,folder):
    folder = Path(folder)
    source = bind()
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    with np.load(folder/"updates.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==frozen["stamp"],"weights")
    start = perf_counter()
    data = load(repo,"test")
    check(not np.intersect1d(data.histories,archive["histories"]).size,"history overlap")
    native = Native()
    timing = dict(read_compile=perf_counter()-start)
    records,checks,stress,trials = {},{},{},[]
    for seed in SEEDS:
        start = perf_counter()
        s = str(seed)
        rows,records[s],checks[s],stress[s] = trial(native,data,seed,archive)
        trials.append(rows)
        timing[s] = perf_counter()-start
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
                checks=checks,stress=stress,gates=gates(paired,checks))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
