"""Test pass over frozen fitted digests. No optimization or test-time adaptation."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from .corpus import load
from .fit import BATCH, HERE, SEEDS, signature, stamp, variants
from .model import BYTES, check, forward, sigmoid


MATCHED = ("numeric","random","parallel","mlp")
PAIRS = [("transfer",k) for k in (*MATCHED,"rewired","ridge")]+[
         ("free","free_random"),("free","transfer")]


def predict(x,p,graph,parallel,drop=None):
    # Each transmitted block is serialized to little endian float32,
    # decoded and used as model input. There is no underlying transport.
    scores = []
    elapsed = 0.
    for offset in range(0,len(x),BATCH):
        block = x[offset:offset+BATCH]
        start = perf_counter()
        y = forward(p,block,graph,parallel,drop,True)[0]
        elapsed += perf_counter()-start
        if graph is not None:
            reference = forward(p,block,graph,parallel,drop,False)[0]
            check(np.array_equal(reference,y),"serialized logits differ")
        scores.append(sigmoid(y))
    return np.concatenate(scores).astype(float),elapsed


def metrics(data,q):
    y = data.y
    check(y.shape==q.shape and np.isfinite(q).all() and q.min()>=0 and q.max()<=1,"prediction")
    counts = np.bincount(data.ids)
    hit = ((q>.5)==y)&(q!=.5)
    cols = [(q-y)**2,hit]
    rows = np.column_stack([np.bincount(data.ids,weights=t)/counts for t in cols])
    by_part = [float(rows[data.half==j,0].mean()) for j in range(2)]
    return rows,dict(brier=float(rows[:,0].mean()),hit=float(rows[:,1].mean()),
               balanced=float(.5*(hit[y==0].mean()+hit[y==1].mean())),
               ties=int((q==.5).sum()),halves=by_part)


def ablation(half,drops,original):
    effects = np.stack([(drops[i]-original)[:,0] for i in range(8)],axis=1)
    parts = np.stack([effects[half==j].mean(axis=0) for j in range(2)])
    leaders = np.argsort(-parts,axis=1,kind="stable")[:,:2]
    common = len(set(leaders[0])&set(leaders[1]))
    spread = np.ptp(parts,axis=1)
    return dict(brier_delta=parts.tolist(),largest=leaders.tolist(),shared=common,
                ranges=spread.tolist(),passed=bool(common and spread.min()>=.0005))


def resample(diff):
    # Compress draws to multiplicities to keep the peak independent of
    # the number of pair/metric combinations.
    rng = np.random.default_rng(2412813)
    n = len(diff)
    values = diff.reshape(n,-1)
    boot = np.empty((4000,values.shape[1]))
    for j in range(0,len(boot),32):
        idx = rng.integers(0,n,size=(32,n))
        counts = np.stack([np.bincount(sample,minlength=n) for sample in idx])
        boot[j:j+32] = (counts @ values)/n
    return np.quantile(boot,[.025,.975],axis=0).reshape(2,*diff.shape[1:])


def comparisons(outputs,half):
    mean = {k:np.mean([result[k] for result in outputs],axis=0) for k in outputs[0]}
    diffs = np.stack([mean[a]-mean[b] for a,b in PAIRS],axis=1)
    bootstrap = resample(diffs)
    summary = {}
    for j,(a,b) in enumerate(PAIRS):
        d = diffs[:,j]
        halves = [float(d[half==i,0].mean()) for i in range(2)]
        seeds = [float((r[a]-r[b])[:,0].mean()) for r in outputs]
        row = {k:[float(d[:,i].mean()),*bootstrap[:,j,i].tolist()]
               for i,k in enumerate(("brier","hit"))}
        row.update(per_seed=seeds,halves=halves,
                   wins=int((d[:,0]<0).sum()),ties=int((d[:,0]==0).sum()))
        summary[a+"_"+b] = row
    return summary


def assess(meta,report,paired):
    primary = {k:paired["transfer_"+k]["brier"][0]<=-.001 for k in (*MATCHED,"rewired")}
    primary.update(halves=max(paired["transfer_random"]["halves"])<=.001,
                   sender=sum(v["sender"]["passed"] for v in report.values())>=2)
    sizes = meta["topology"]["free"]["final_sizes"]
    secondary = dict(split=sum("-" in v for v in sizes)>=2,
                     beat_random=paired["free_free_random"]["brier"][0]<=-.001,
                     match_ring=paired["free_transfer"]["brier"][0]<=0)
    return dict(primary=primary,passed=all(primary.values()),secondary=secondary,
                extra_passed=all(secondary.values()))


def evaluate(repo,private_folder):
    private_folder = Path(private_folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(frozen["files"]==signature(),"changed fitting program")
    with np.load(private_folder/"scratch.npz",allow_pickle=False) as archive:
        fitted = {k:archive[k] for k in archive.files}
    check(stamp(fitted)==frozen["archive"],"fitted values changed")
    start = perf_counter()
    data = load(repo,"test")
    times = dict(read=perf_counter()-start)
    check(not np.intersect1d(fitted["histories"],data.histories).size,"history overlap")
    base = fitted["ridge"]
    scores = np.clip(data.x @ base[:-1]+base[-1],0.,1.)
    ridge,linear = metrics(data,scores)
    trials,stats,tally = [],{},{}
    for seed in SEEDS:
        old = frozen["trained"][str(seed)]
        active = variants(np.array(old["ring"]["last_graph"]),np.array(old["free"]["last_graph"]),seed)
        current = {}
        metric = {}
        drops = []
        times[str(seed)] = {}
        for name,(graph,parallel) in active.items():
            prefix = f"{seed}_{name}_"
            p = {k[len(prefix):]:v for k,v in fitted.items() if k.startswith(prefix)
                 and len(k)==len(prefix)+1}
            check(stamp(p)==old["refit"][name]["weights"],"state alias")
            check((graph is None and old["refit"][name]["graph"] is None) or
                  np.array_equal(graph,old["refit"][name]["graph"]),"graph alias")
            q,elapsed = predict(data.x,p,graph,parallel)
            times[str(seed)][name] = elapsed
            current[name],metric[name] = metrics(data,q)
            if name=="transfer":
                r,_ = predict(data.x,p,active["random"][0],False)
                current["rewired"],metric["rewired"] = metrics(data,r)
                for sender in range(8):
                    r,_ = predict(data.x,p,graph,False,sender)
                    drops.append(metrics(data,r)[0])
        current["ridge"] = ridge
        metric["ridge"] = linear
        stats[str(seed)] = dict(scores=metric,sender=ablation(data.half,drops,current["transfer"]))
        trials.append(current)
    for name in metric:
        entries = [v["scores"][name] for v in stats.values()]
        tally[name] = {k:float(np.mean([v[k] for v in entries])) for k in ("brier","hit","balanced")}
        tally[name]["halves"] = np.mean([v["halves"] for v in entries],axis=0).tolist()
    paired = comparisons(trials,data.half)
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (private_folder/"score_times.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(fitted=frozen["archive"],corpus=data.meta,serial_bytes_per_graph=BYTES*len(data.x),
                aggregate=tally,seeds=stats,paired=paired,checks=assess(frozen,stats,paired))


if __name__=="__main__":
    print(json.dumps(evaluate(sys.argv[1],sys.argv[2]),sort_keys=True,indent=1,allow_nan=False))
