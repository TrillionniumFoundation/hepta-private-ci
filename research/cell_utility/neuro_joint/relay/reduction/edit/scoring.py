"""Report deployment loss under each adaptation rule and after source withdrawal."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ...corpus import load
from ...fit import SEEDS,stamp
from ...model import check,sigmoid
from ...scoring import metrics
from ..fit import extract
from ..scoring import serialized
from .adapt import LEDGER,STAGES,star
from .fit import HERE,inputs,program


def trial(data,p,hi,archive,seed):
    x = data.x
    features,baseline,z,hidden = star(x,p,hi,"pair")
    rows,results,errors = {},{},{}
    for stage in STAGES:
        def value(method,s=stage):
            return archive[f"{seed}_{method}_{s}"]
        def direct_scores(method,s):
            w = value(method,s)
            if method=="tangent":
                return sigmoid(z+hidden@w)
            return np.clip(baseline+features[:,:len(w)]@w,0.,1.)
        out = {k:direct_scores(k,stage) for k in LEDGER}
        delta = hidden@value("tangent")
        out.update(tangent_linearized=np.clip(baseline+baseline*(1-baseline)*delta,0.,1.),
                   matched=np.clip(baseline+features@value("matched"),0.,1.),
                   output=sigmoid(hidden@value("output")),baseline=baseline)
        model = extract(archive,seed,"full_"+stage)
        out["tree"] = serialized(x,model)[0]
        out["star"] = star(x,{k:v.astype(float) for k,v in model.items()},hi,"full")[1]
        if stage=="removed":
            for k in LEDGER:
                errors[k] = float(np.max(np.abs(direct_scores(k,"clean")-out[k])))
        rows[stage],results[stage] = {},{}
        for name,q in out.items():
            rows[stage][name],results[stage][name] = metrics(data,q)
    return rows,results,errors


def compare(rows):
    names = sorted(set(rows["complete"])-{"pair"})
    pairs = [(s,k) for s in STAGES for k in names]
    delta = np.stack([rows[s]["pair"]-rows[s][k] for s,k in pairs],axis=1)
    rng = np.random.default_rng(2412871)
    n = len(delta)
    boot = np.empty((4000,len(pairs),2))
    for j in range(0,len(boot),32):
        idx = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(v,minlength=n) for v in idx])
        boot[j:j+32] = (counts@delta.reshape(n,-1)).reshape(32,len(pairs),2)/n
    result = {s:{} for s in STAGES}
    for j,(s,k) in enumerate(pairs):
        result[s][k] = {name:[float(delta[:,j,i].mean()),*np.quantile(boot[:,j,i],[.025,.975]).tolist()]
                        for i,name in enumerate(("brier","hit"))}
    return result


def gates(paired,withdraw):
    row = {k:v["brier"] for k,v in paired["complete"].items()}
    return dict(improvement=row["baseline"][0]<=-.001 and row["baseline"][2]<0,
                matched=row["matched"][0]<=0 and row["matched"][2]<.0005,
                full_tree=row["tree"][2]<.001,full_star=row["star"][2]<.001,
                withdrawal=max(v for seed in withdraw.values() for v in seed.values())<1e-8)


def speed(clock):
    result = {}
    for field in ("cpu","wall"):
        component = {}
        for name,cost in clock[str(SEEDS[0])].items():
            component[name] = {part:float(np.median([clock[str(s)][name][part][field] for s in SEEDS]))
                               for part in cost}
        result[field] = component
    result["passed"] = all(result[k]["pair"]["charged"]<result[k][name]["charged"]
                           for k in ("cpu","wall") for name in ("matched","full"))
    return result


def evaluate(repo,relay,previous,folder):
    folder = Path(folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(frozen["program"]==program(),"program drift")
    old,saved,constants = inputs(relay,previous)
    check(old["inputs"]==frozen["inputs"],"data drift")
    previous_score = json.loads((HERE.parent/"results.json").read_text())
    with np.load(folder/"updates.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==frozen["stamp"],"changed models")
    start = perf_counter()
    test = load(repo,"test")
    check(test.meta==previous_score["corpus"] and
          not np.intersect1d(test.histories,saved["histories"]).size,"test drift")
    clock = dict(read=perf_counter()-start)
    reports,errors,raw = {},{},[]
    for seed in SEEDS:
        start = perf_counter()
        p = {k:v.astype(float) for k,v in extract(saved,seed,"mlp").items()}
        key = str(seed)
        rows,reports[key],errors[key] = trial(test,p,constants[f"{seed}_limits"],archive,seed)
        check(reports[key]["complete"]["baseline"]==previous_score["seeds"][key]["scores"]["q8"],
              "old deployment drift")
        clock[key] = perf_counter()-start
        raw.append(rows)
    summary = {}
    mean = {}
    for stage in STAGES:
        mean[stage],summary[stage] = {},{}
        for name in raw[0][stage]:
            mean[stage][name] = np.mean([s[stage][name] for s in raw],axis=0)
            summary[stage][name] = {k:np.mean([s[stage][name][k] for s in reports.values()],axis=0).tolist()
                                    for k in ("brier","hit","halves","balanced")}
    start = perf_counter()
    paired = compare(mean)
    clock["bootstrap"] = perf_counter()-start
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(clock,indent=1,sort_keys=True))
    times = json.loads((folder/"train.json").read_text())
    (folder/"median.json").write_text(json.dumps(speed(times),indent=1,sort_keys=True))
    return dict(stamp=frozen["stamp"],corpus=test.meta,summary=summary,seeds=reports,
                withdrawal=errors,paired=paired,gates=gates(paired,errors))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
