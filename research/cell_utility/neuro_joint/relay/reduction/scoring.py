"""Compare task risk and rebuild discrepancy at the same weights."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..fit import BATCH,SEEDS,stamp
from ..model import check,sigmoid
from ..scoring import load,metrics,predict
from .fit import HERE,extract,original,signatures
from .tree import BITS,LEVELS,STAR,forward,parts,quantized,readout


REFERENCES = ("mlp","numeric","transfer")
OUTAGES = {**{f"drop{j}":[j] for j in range(8)},
           **{f"subtree{j}":list(range(j,j+(j&-j))) for j in (2,4,6)}}


def errors(q,y):
    d = np.abs(q-y)
    return dict(mean=float(d.mean()),maximum=float(d.max()))


def serialized(x,p,tree=LEVELS):
    total = 0
    rows = []
    for j in range(0,len(x),BATCH):
        logits,_,size = forward(x[j:j+BATCH],p,tree)
        total += size
        rows.append(sigmoid(logits))
    return np.concatenate(rows).astype(float),total


def trial(data,seed,previous,saved,archive):
    timings,q,stats = {},{},{}
    def clock(k,f,*args):
        start = perf_counter()
        result = f(*args)
        timings[k] = perf_counter()-start
        return result
    for k in REFERENCES:
        model = extract(saved,seed,k)
        row = previous["refit"][k]
        check(stamp(model)==row["weights"],"old model")
        graph = None if k=="mlp" else np.array(row["graph"])
        q[k],timings[k] = predict(data.x,model,graph,False)
    p = extract(saved,seed,"mlp")
    new = extract(archive,seed,"tree")
    central,timings["refit_dense"] = predict(data.x,new,None,False)
    for k,model,tree in (("tree",p,LEVELS),("star",p,STAR),("refit",new,LEVELS)):
        q[k],payload = clock(k,serialized,data.x,model,tree)
        check(payload==140*len(data.x),"transport")
        stats[k] = dict(payload=payload,fixed=errors(q[k],central if k=="refit" else q["mlp"]))
    stats["refit"]["drift"] = errors(q["refit"],q["mlp"])
    double = {k:v.astype(float) for k,v in p.items()}
    _,values = clock("shared_local_f64",parts,data.x.astype(float),double)
    base = values.sum(axis=0)
    ref = sigmoid(readout(base,double)[0])
    stats["fp64_vs_dense"] = errors(ref,q["mlp"])
    for n in BITS:
        name = f"q{n}"
        logits,size,radius,clips = clock(name,quantized,values,double,archive[f"{seed}_limits"],n)
        check(size==len(data.x)*7*((n*5+7)//8),"code size")
        q[name] = sigmoid(logits)
        check(np.all(np.abs(q[name]-ref)<=radius+1e-12),"bound")
        stats[name] = dict(payload=size,clipped=clips,coordinates=len(data.x)*35,
                           fixed=errors(q[name],q["mlp"]),vs_fp64=errors(q[name],ref),
                           mean_radius=float(radius.mean()),max_radius=float(radius.max()))
    for name,indices in OUTAGES.items():
        missing = base-values[indices].sum(axis=0)
        q[name] = sigmoid(readout(missing,double)[0])
    rows,result = {},{}
    for name,value in q.items():
        rows[name],result[name] = metrics(data,value)
    return rows,dict(scores=result,diagnostics=stats),timings


def summarize(records):
    report = {}
    first = next(iter(records.values()))["scores"]
    for k in first:
        report[k] = {tag:np.mean([v["scores"][k][tag] for v in records.values()],axis=0).tolist()
                     for tag in ("brier","hit","halves","balanced")}
    return report


def compare(seeds):
    cols = [k for k in seeds[0] if k not in REFERENCES]
    pairs = [(k,b) for k in cols for b in REFERENCES]
    average = {k:np.mean([s[k] for s in seeds],axis=0) for k in seeds[0]}
    delta = np.stack([average[k]-average[b] for k,b in pairs],axis=1)
    n = len(delta)
    samples = np.empty((4000,len(pairs),2))
    rng = np.random.default_rng(2412860)
    for j in range(0,len(samples),32):
        indices = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(v,minlength=n) for v in indices])
        samples[j:j+32] = (counts@delta.reshape(n,-1)).reshape(32,len(pairs),2)/n
    out = {k:{} for k in cols}
    for j,(k,b) in enumerate(pairs):
        out[k][b] = {name:[float(delta[:,j,i].mean()),*np.quantile(samples[:,j,i],[.025,.975]).tolist()]
                     for i,name in enumerate(("brier","hit"))}
    return out


def gates(frozen,report,paired,n):
    stats = [r["diagnostics"] for r in report.values()]
    star = dict(payload=all(v["q8"]["payload"]<=35*n for v in stats),
                dense=paired["q8"]["mlp"]["brier"][2]<.0005)
    for name in ("numeric","transfer"):
        mean,_,upper = paired["q8"][name]["brier"]
        star[name] = mean<=-.001 and upper<0
    train = frozen["inputs"]["parts"]["B"]["steps"]*10
    tree = dict(payload=all(max(v["sent"],v["reply"])<=140*train for v in frozen["fits"].values()),
                fixed=all(v[k]["fixed"]["maximum"]<1e-5 for v in stats for k in ("tree","refit")),
                refit=paired["refit"]["mlp"]["brier"][2]<.001)
    return dict(tree=tree,q8=star,passed=all(star.values()) and all(tree.values()))


def evaluate(repo,relay,folder):
    folder = Path(folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(frozen["program"]==signatures(),"changed program")
    baseline = json.loads((HERE.parent/"results.json").read_text())
    old,saved = original(relay)
    with np.load(folder/"fits.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==frozen["stamp"] and old["archive"]==frozen["previous"],"training state")
    start = perf_counter()
    data = load(repo,"test")
    check(not np.intersect1d(data.histories,saved["histories"]).size and
          baseline["corpus"]==data.meta,"wrong test")
    timers,report,trials = dict(read=perf_counter()-start),{},[]
    for seed in SEEDS:
        key = str(seed)
        rows,report[key],timers[key] = trial(data,seed,old["trained"][key],saved,archive)
        trials.append(rows)
        for name in REFERENCES:
            check(report[key]["scores"][name]==baseline["seeds"][key]["scores"][name],"old scores")
    aggregate = summarize(report)
    start = perf_counter()
    paired = compare(trials)
    timers["bootstrap"] = perf_counter()-start
    timers["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(timers,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],corpus=data.meta,aggregate=aggregate,paired=paired,seeds=report,
                outages=OUTAGES,gates=gates(frozen,report,paired,len(data.x)))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
