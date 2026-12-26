"""Evaluate the frozen controller and all B models with one actual path per input."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import BATCH, stamp
from ..graph import BASE, ring
from ..model import check, forward as basic_forward, sigmoid
from ..scoring import metrics
from .fit import ARMS, GRAPH, HERE, SEEDS, bytes_per_example, signatures
from .model import forward


CONTROLS = ("forward","reverse","random","parallel","mlp")
EVAL = (*ARMS,"invert")


def predict(arm,p,gate,data,rate,seed):
    stream = np.random.default_rng([seed,3,11])
    scores,dirs,probs = [],[],[]
    elapsed = 0.
    for j in range(0,len(data.x),BATCH):
        x = data.x[j:j+BATCH]
        u = stream.random(len(x)) if arm=="random" else None
        start = perf_counter()
        if arm in ("plain","large"):
            g = ring(BASE) if arm=="plain" else None
            logits,_ = basic_forward(p,x,g,serialized=True)
        else:
            logits,tape = forward(p,gate,x,arm,u,rate,True)
        elapsed += perf_counter()-start
        if arm in GRAPH or arm=="invert" or arm=="mlp":
            reference = forward(p,gate,x,arm,u,rate,False)[0]
            check(np.array_equal(logits,reference),"wire drift")
            if arm!="mlp":
                dirs.append(tape[-1])
                probs.append(tape[-2])
        scores.append(sigmoid(logits))
    return (np.concatenate(scores).astype(float),np.concatenate(dirs) if dirs else None,
            np.concatenate(probs) if probs else None,elapsed)


def unpack(models,key,expected):
    p = {k[len(key)+1:]:v for k,v in models.items() if k.startswith(key+"_")}
    check(stamp(p)==expected,"incorrect fit")
    return p


def compare(rows):
    controls = [k for k in EVAL if k!="dynamic"]
    means = {k:np.mean([q[k] for q in rows],axis=0) for k in EVAL}
    gaps = np.stack([means["dynamic"]-means[k] for k in controls],axis=1)
    n = len(gaps)
    boot = np.empty((4000,len(controls),2))
    rng = np.random.default_rng(2412833)
    for j in range(0,len(boot),32):
        idx = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(x,minlength=n) for x in idx])
        boot[j:j+32] = (counts @ gaps.reshape(n,-1)).reshape(32,len(controls),2)/n
    output = {}
    for j,k in enumerate(controls):
        output[k] = {field:[float(gaps[:,j,i].mean()),*np.quantile(boot[:,j,i],[.025,.975]).tolist()]
                     for i,field in enumerate(("brier","hit"))}
        output[k]["per_seed"] = [float((r["dynamic"]-r[k])[:,0].mean()) for r in rows]
    return output


def claims(paired,diagnostics):
    tests = {k:paired[k]["brier"][0]<=-.001 for k in (*CONTROLS,"invert")}
    tests["balance"] = all(.05<=row["reverse"]<=.95 for row in diagnostics.values())
    return tests


def run(repo,folder):
    folder = Path(folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(frozen["program"]==signatures(),"changed program")
    with np.load(folder/"models.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"state drift")
    start = perf_counter()
    data = load(repo,"test")
    times = dict(read=perf_counter()-start)
    check(not np.intersect1d(data.histories,models["histories"]).size,"overlap")
    per_seed,diagnostics,samples = {},{},[]
    for seed in SEEDS:
        info = frozen["fits"][str(seed)]
        gate = unpack(models,f"{seed}_gate",info["controller"])
        outputs,metrics_by_arm,directions,forecasts = {},{},{},{}
        for arm in EVAL:
            stored = arm if arm!="invert" else "dynamic"
            p = unpack(models,f"{seed}_{stored}",info["refits"][stored]["weights"])
            q,s,c,t = predict(arm,p,gate,data,info["frequency"],seed)
            times[f"{seed}_{arm}"] = t
            outputs[arm],metrics_by_arm[arm] = metrics(data,q)
            if arm=="dynamic":
                reference = c
            if s is not None:
                check(np.array_equal(reference,c),"changed context")
                directions[arm] = s
            forecasts[arm] = q>.5
        rev = directions["dynamic"]
        check(np.array_equal(rev,directions["parallel"]) and
              np.array_equal(~rev,directions["invert"]),"incorrect path")
        cache = dict(reverse=float(rev.mean()),random_reverse=float(directions["random"].mean()),
                     probability=float(reference.mean()),std=float(reference.std()),
                     reverse_halves=[float(rev[data.half[data.ids]==i].mean()) for i in (0,1)],
                     per_dialog_both=int(((np.bincount(data.ids,weights=rev)>0)&
                                          (np.bincount(data.ids,weights=~rev)>0)).sum()),
                     disagreement={k:float((rev!=d).mean()) for k,d in directions.items()},
                     prediction_change={k:float((forecasts["dynamic"]!=v).mean()) for k,v in forecasts.items()})
        diagnostics[str(seed)] = cache
        per_seed[str(seed)] = metrics_by_arm
        samples.append(outputs)
    paired = compare(samples)
    tests = claims(paired,diagnostics)
    means = {}
    for k in EVAL:
        columns = [r[k] for r in per_seed.values()]
        terms = {j:float(np.mean([v[j] for v in columns])) for j in ("brier","hit","balanced")}
        terms["halves"] = np.mean([v["halves"] for v in columns],axis=0).tolist()
        means[k] = terms
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(inputs=data.meta,stamp=frozen["stamp"],means=means,paired=paired,
                per_seed=per_seed,diagnostics=diagnostics,tests=tests,passed=all(tests.values()),
                delivery={k:len(data.x)*bytes_per_example(k) for k in EVAL})


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],sys.argv[2]),sort_keys=True,indent=1,allow_nan=False))
