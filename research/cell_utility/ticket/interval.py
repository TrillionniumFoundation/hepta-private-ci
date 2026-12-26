"""One-integer bias conditioned on completed training traces only."""
import json
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_limits

from .cold import pools, delta
from .fit import hidden, bp, digest, pack, SEEDS
from .stream import fresh, init, insert, measured
from .score import HERE, group, summarize
from .source import get, K, need

L = 1 << 20


def quantized(model, x):
    h,w = model
    z = hidden(x,h) @ w
    need(np.isfinite(z).all() and np.max(np.abs(z)) < 1 << 30)
    return np.rint(z * L).astype(np.int64), z.argmax(axis=1)


def margins(q, y, offsets):
    need(q.shape == (len(y),K) and q.dtype == np.int64)
    need(np.min(q) > -(1<<60) and np.max(q) < (1<<60))
    need(len(y) == offsets[-1] and offsets[0] == 0 and np.all(np.diff(offsets)>0))
    need(np.min(y)>=0 and np.max(y)<K)
    j = q[:,1:].argmax(axis=1) + 1
    g = q[np.arange(len(j)),j] - q[:,0]
    bad = (y>0) & (y!=j)
    # Half-open intervals, already clipped to the bounded domain.
    l = np.maximum(-L, np.where(y==0,g,-L))
    r = np.minimum(L+1, np.where(bad,-L,np.where(y==0,L+1,g)))
    a = np.maximum.reduceat(l,offsets[:-1])
    b = np.minimum.reduceat(r,offsets[:-1])
    fail = np.logical_or.reduceat(bad,offsets[:-1])
    return a,b,fail,l,r,j,g


def optimum(a,b):
    valid = a < b
    lo, hi = a[valid], b[valid]
    cuts, idx = np.unique(np.r_[lo,hi,-L,L+1],return_inverse=True)
    n = len(lo)
    cnt = np.bincount(idx[:n],minlength=len(cuts)) - np.bincount(idx[n:n+n],minlength=len(cuts))
    levels = np.cumsum(cnt)[:-1]
    best = levels.max()
    where = np.flatnonzero(levels == best)
    options = np.maximum(cuts[where], np.minimum(0,cuts[where+1]-1))
    t = int(options[np.argmin(np.abs(options))])
    need(np.count_nonzero((a<=t) & (t<b)) == best)
    return [t,int(best)]


def train_bias(model, data):
    parts = [margins(quantized(model,x)[0],y,o) for x,y,o in data]
    def sweep(i):
        return optimum(*(np.concatenate([part[j] for part in parts]) for j in (i,i+1)))
    return {"trace":sweep(0), "step":sweep(3)}


def selected(panel, model):
    pairs, keep = panel
    vectors, labels, lengths, raw = [], [], [], []
    offset = 0
    for x,y,o in pairs:
        size = np.diff(o)
        mask = keep[offset:offset+len(size)]
        offset += len(size)
        q,f = quantized(model,x)
        chosen = np.repeat(mask,size)
        vectors.append(q[chosen])
        labels.append(y[chosen])
        lengths.append(size[mask])
        raw.append(f[chosen])
    need(offset==len(keep))
    return (np.vstack(vectors),np.concatenate(labels),
            np.r_[0,np.cumsum(np.concatenate(lengths))], np.concatenate(raw))


def evaluate_panel(panel, model, trained, reference):
    q,y,o,f = selected(panel,model)
    old = group(y,f,o)
    need(reference == dict(digest=digest(model),**summarize(old)))
    a,b,fail,l,r,j,g = margins(q,y,o)
    best = optimum(a,b)
    def score(t):
        # Independent full-vector addition, including actual ties.
        z = q.copy()
        z[:,0] += t
        answer = z.argmax(axis=1)
        need(np.array_equal(answer,np.where(g>t,j,0)))
        rows = group(y,answer,o)
        need(np.array_equal(rows[:,0],(a<=t)&(t<b)))
        need(int(rows[:,1].sum())==np.count_nonzero((l<=t)&(t<r)))
        return rows
    result = {"float":old, "zero":score(0)}
    for k in ("trace","step"):
        result[k] = score(trained[k][0])
    possible = int((a<b).sum())
    deficit = dict(wrong_class=int(fail.sum()),
                   conflict=int(((~fail)&(a>=b)).sum()),
                   disagreement=possible-best[1],
                   selection=best[1]-int(result["trace"][:,0].sum()))
    need(min(deficit.values())>=0)
    need(sum(deficit.values())==len(a)-int(result["trace"][:,0].sum()))
    return result, dict(learned=trained, retrospective=best, deficit=deficit)


def stats(results):
    changes = {a+"_minus_"+b:delta(results[a],results[b]) for a,b in [
        ("zero","float"),("trace","zero"),("step","zero"),("trace","step")]}
    return dict(summary={k:summarize(v) for k,v in results.items()},changes=changes)


def run(blocks, panels, test, seed, original):
    base = bp([v[:2] for v in blocks[:1]],seed)
    state, frozen = init(base[0],[v[:2] for v in blocks[:1]],range(1))
    models = dict(initial=base, frozen=frozen, increment=frozen, once=base, eight=base)
    pooled = {k:{t:[] for t in ("float","zero","trace","step")} for k in models}
    reports,timing = {},{}
    for i in range(1,17):
        report = {}
        timing[i] = {}
        keys = list(models)
        start = (seed+i)%len(keys)
        for k in keys[start:]+keys[:start]:
            p = models[k]
            trained,timing[i][k] = measured(lambda:train_bias(p,blocks[:i]))
            panel = panels[i] if i<16 else test
            values,d = evaluate_panel(panel,p,trained,original["prefixes"][str(i)][k])
            report[k] = dict(**d,**stats(values))
            if i<16:
                for a,b in values.items():
                    pooled[k][a].append(b)
        reports[i] = report
        if i<16:
            block = blocks[i][:2]
            models["increment"] = insert(state,i,block)
            for k,n in [("once",1),("eight",8)]:
                models[k] = fresh(models[k],block,seed,i,epochs=n)
    all_rows = {k:{a:np.vstack(b) for a,b in v.items()} for k,v in pooled.items()}
    diffs = {k:delta(all_rows["increment"]["trace"],all_rows[k][which])
             for k,which in [("increment","zero"),("frozen","trace"),("once","float"),("eight","float")]}
    combined = {k:stats(v) for k,v in all_rows.items()}
    for k,z in combined.items():
        need(z["summary"]["float"] == original["prequential"]["scores"][k])
        z["deficit"] = {name:sum(reports[i][k]["deficit"][name] for i in range(1,16))
                        for name in reports[1][k]["deficit"]}
    return dict(combined=combined,comparisons=diffs,batches=reports),timing


def experiment(out):
    panels,test = pools(out)
    blocks = [(x,y,get(out,i)["offset"]) for i,(x,y) in enumerate(pack(out,0))]
    old = json.loads((HERE/"cold.json").read_bytes())
    data,cost = {},{}
    for seed in SEEDS:
        data[seed],cost[seed] = run(blocks,panels,test,seed,old[str(seed)])
        print("matched",seed,file=sys.stderr,flush=True)
    return data,cost


if __name__=="__main__":
    with threadpool_limits(limits=1):
        s,c = experiment(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(c,sort_keys=True,indent=2)+"\n")
    print(json.dumps(s,sort_keys=True,separators=(",",":")))
