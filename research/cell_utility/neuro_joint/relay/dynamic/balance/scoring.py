"""Disjoint retrospective evaluation. No test-time normalization."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ...corpus import load
from ...fit import stamp
from ...model import check
from ...scoring import metrics
from ..scoring import predict,unpack
from .fit import HERE, KINDS, SEEDS, choices, prior, signatures


def evaluate(data,models,tag,record,old,times):
    keys = ("dynamic","forward","reverse") if old else choices(tag.split("_")[-1])
    cfg = dict(gate=record["controller"],rate=record["frequency"]) if old else record["recenter"]
    baseline = record["refits"] if old else record["arms"]
    gate = unpack(models,tag+"_gate",cfg["gate"])
    rows,results = {},{}
    for k in keys:
        name = f"{tag}_{k}"
        p = unpack(models,name,baseline[k]["weights"])
        q,d,context,times[name] = predict(k,p,gate,data,cfg["rate"],int(tag.split("_")[0]))
        rows[k],results[k] = metrics(data,q)
        if k=="dynamic":
            base = context
            reverse = d
        elif k!="mlp":
            check(np.array_equal(base,context),"context changed")
            if k=="parallel":
                check(np.array_equal(reverse,d),"different direction")
    groups = [data.half[data.ids]==i for i in range(2)]
    stats = dict(rate=float(reverse.mean()),ties=int((base==.5).sum()),
                 prob_mean=float(base.mean()),prob_std=float(base.std()),
                 halves=[float(reverse[x].mean()) for x in groups])
    rows["fixed_mean"] = (rows["forward"]+rows["reverse"])*.5
    rows["gain"] = rows["fixed_mean"]-rows["dynamic"]
    return rows,dict(scores=results,stats=stats,benefit=float(rows["gain"][:,0].mean()))


def compare(trials):
    pairs = {}
    for k in ("forward","reverse","random","parallel","mlp","fixed_mean"):
        pairs[k] = np.stack([q["center"]["dynamic"]-q["center"][k] for q in trials])
    for kind in ("old","relocated","logistic"):
        for k in ("dynamic","gain","fixed_mean"):
            pairs[k+"_"+kind] = np.stack([q["center"][k]-q[kind][k] for q in trials])
    names = list(pairs)
    diff = np.stack([pairs[k].mean(axis=0) for k in names],axis=1)
    n = len(diff)
    rng = np.random.default_rng(2412834)
    boot = np.empty((4000,len(names),2))
    for j in range(0,len(boot),32):
        draw = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(x,minlength=n) for x in draw])
        boot[j:j+32] = (counts @ diff.reshape(n,-1)).reshape(32,len(names),2)/n
    result = {}
    for j,k in enumerate(names):
        out = {tag:[float(diff[:,j,i].mean()),*np.quantile(boot[:,j,i],[.025,.975]).tolist()]
               for i,tag in enumerate(("brier","hit"))}
        out["per_seed"] = pairs[k][:,:,0].mean(axis=1).tolist()
        result[k] = out
    return result


def assess(reports,pairs):
    checks = {k:pairs[k]["brier"][0]<=-.001 for k in
              ("forward","reverse","random","parallel","mlp","dynamic_old")}
    checks.update({k:pairs[k]["brier"][0]>=.001 for k in ("gain_old","gain_relocated")})
    checks["balance"] = all(.35<=v["center"]["stats"]["rate"]<=.65 for v in reports.values())
    return checks


def run(repo,previous,folder):
    locked,old = prior(previous)
    checks = json.loads((HERE.parent/"results.json").read_text())
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(frozen["program"]==signatures() and frozen["previous"]==locked["stamp"],"program")
    folder = Path(folder)
    with np.load(folder/"models.npz",allow_pickle=False) as arrays:
        states = {k:arrays[k] for k in arrays.files}
    check(frozen["stamp"]==stamp(states),"changed checkpoint")
    start = perf_counter()
    data = load(repo,"test")
    times = dict(read=perf_counter()-start)
    check(not np.intersect1d(states["histories"],data.histories).size and
          data.meta==checks["inputs"],"corpus")
    trials,reports = [],{}
    for seed in SEEDS:
        s = str(seed)
        base,ref = evaluate(data,old,s,locked["fits"][s],True,times)
        for arm,row in ref["scores"].items():
            check(row==checks["per_seed"][s][arm],"original replay mismatch")
        outputs = dict(old=base)
        reports[s] = dict(old=ref)
        for kind in KINDS:
            record = frozen["logs"][s][kind]
            outputs[kind],result = evaluate(data,states,s+"_"+kind,record,False,times)
            reports[s][kind] = result
        trials.append(outputs)
    summaries = {}
    for kind in ("old",*KINDS):
        subset = [r[kind] for r in reports.values()]
        scores = {}
        for arm in subset[0]["scores"]:
            scores[arm] = {k:float(np.mean([r["scores"][arm][k] for r in subset]))
                           for k in ("brier","hit","balanced")}
        summaries[kind] = dict(scores=scores,benefit=float(np.mean([r["benefit"] for r in subset])))
    paired = compare(trials)
    tests = assess(reports,paired)
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(inputs=data.meta,stamp=frozen["stamp"],summaries=summaries,paired=paired,
                reports=reports,tests=tests,passed=all(tests.values()))


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
