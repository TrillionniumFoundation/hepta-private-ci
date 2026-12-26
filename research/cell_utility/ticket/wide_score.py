"""Score all frozen sparse variants on the disclosed dialogue panel."""
import json
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_limits

from .source import need, get
from .score import HERE, summarize, masks, group
from .wide import load
from .fit import digest, infer, SEEDS
from .quadratic import clock, interval


def paired(d,others):
    n = len(d)
    cols = [d[:,4]]
    for a in others.values():
        need(np.array_equal(a[:,[2,4]], d[:,[2,4]]))
        cols.extend([d[:,0]-a[:,0], d[:,3]-a[:,3]])
    m = np.column_stack(cols).astype(float)
    def ratios(p):
        need(p[:,0].min()>0)
        return np.stack([p[:,1::2]/n,p[:,2::2]/p[:,:1]],axis=2)
    actual = ratios(m.sum(axis=0,keepdims=True))[0]
    draws = []
    rng = np.random.default_rng(607)
    for _ in range(64):
        idx = rng.integers(0,n,size=(64,n))
        counts = np.vstack([np.bincount(r,minlength=n) for r in idx])
        draws.append(ratios(counts @ m))
    low = np.sort(np.vstack(draws),axis=0)[17]
    return {k:dict(gap=actual[i].tolist(), lower=low[i].tolist(),
                   noninferior=bool(np.all(low[i]>=[-.01,-.02]))) for i,k in enumerate(others)}


def read(name):
    return json.loads((HERE/("wide_"+name+".json")).read_bytes())


def score(root):
    pins,training = read("lock"),read("cost")
    need(len(pins)==33)
    known = set(k for i in range(16) for k in get(root,i)["keys"])
    start = clock()
    data = [load(root,i) for i in range(16,20)]
    times = dict(load=interval(start))
    mask = masks(known,[k for _,v in data for k in v["keys"]])
    tag = np.repeat(np.arange(16,20),[len(v["keys"]) for _,v in data])[mask]
    need(len(tag)==4700)
    report,values = {},{}
    for name in np.random.default_rng(1721).permutation(sorted(pins)):
        with np.load(root/"wide_models"/(name+".npz"),allow_pickle=False) as z:
            model = (z["b"],z["w"])
        need(digest(model)==pins[name]["digest"])
        start = clock()
        choices = [infer(model,x) for x,d in data]
        times[str(name)] = interval(start)
        table = np.vstack([group(d["y"][:,0],pred,d["offset"])
                           for (_,d),pred in zip(data,choices,strict=True)])
        a = table[mask]
        row = summarize(a)
        need(row["steps"]==46987 and row["calls"]==16950)
        values[str(name)] = a
        report[str(name)] = dict(unique=row,raw=summarize(table),
                                 files=[summarize(a[tag==i]) for i in range(16,20)])
    d = values["41_all"]
    for seed in SEEDS:
        need(np.array_equal(d,values[f"{seed}_all"]))
    full = {f"{s}_{batch}_8":values[f"{s}_{batch}_8"] for s in SEEDS for batch in (512,2048)}
    checks = paired(d,full)
    quality = all(r["noninferior"] for r in checks.values())
    costs = {k:training[k][0] for k in report}
    slowest = max(costs[f"{s}_all"] for s in SEEDS)
    fastest = min(costs[f"{s}_{b}_1"] for s in SEEDS for b in (512,2048))
    gates = dict(full=checks,quality=quality, speed=slowest<fastest,passed=bool(quality and slowest<fastest))
    return dict(scores=report,gate=gates),times


if __name__=="__main__":
    with threadpool_limits(limits=1):
        result,times = score(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(times,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2,sort_keys=True))
