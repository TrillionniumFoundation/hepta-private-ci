"""Fixed map, identical owner prefixes and whole-dialogue uncertainty."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
import time

import numpy as np

from prefix import root
from .counts import HERE,learn
from .data import require,stream
from .predict import probabilities,generation


def compare(rates,seed):
    names = ("five","shifted")
    d = np.column_stack([rates[k]-rates["primary"] for k in names])
    n = len(d)
    boot = np.empty((10000,2))
    rng = np.random.default_rng(seed)
    for j in range(0,len(boot),100):
        boot[j:j+100] = d[rng.integers(0,n,(100,n))].mean(axis=1)
    limits = np.quantile(boot,[.00625,.99375],axis=0)
    return {k:dict(delta=float(d[:,i].mean()),adjusted=limits[:,i].tolist(),
                   passed=bool(limits[0,i]>0)) for i,k in enumerate(names)}


def panel(repo,split,snapshots,seen):
    totals = {name:m.sum(axis=1) for name,m in snapshots.items()}
    counts = Counter()
    records = defaultdict(Counter)
    groups = defaultdict(list)
    unique = set()
    for _,batch in stream(repo,split):
        size,answer = batch.size,batch.answer
        start = np.cumsum(size)-size
        stop = start+size-1
        observed = np.array([q in seen for q in batch.strings])
        unique.update(batch.strings)
        weights = np.bincount(batch.group,weights=size)
        counts["groups"] += len(weights)
        counts["responses"] += len(size)
        counts["targets"] += len(answer)
        counts["bytes"] += len(answer)-len(size)
        counts["seen_responses"] += int(observed.sum())
        counts["seen_targets"] += int(size[observed].sum())
        for name,m in snapshots.items():
            values = probabilities(m,totals[name],batch.ids,answer,batch.decoy)
            for k,p in values.items():
                if name!="8" and k!="primary":
                    continue
                require(np.all((p>0)&(p<=1)),"probability range")
                label = k if name=="8" else "primary_"+name
                cost = -np.log2(p)
                by_text = np.add.reduceat(cost,start)
                now = records[label]
                now["sum"] += float(by_text.sum())
                now["first"] += float(cost[start].sum())
                now["end"] += float(cost[stop].sum())
                now["seen"] += float(by_text[observed].sum())
                groups[label].append(np.bincount(batch.group,weights=by_text)/weights)
    rates = {k:np.concatenate(v) for k,v in groups.items()}
    scores = {}
    for k,v in records.items():
        scores[k] = dict(bps=v["sum"]/counts["targets"],bpb=v["sum"]/counts["bytes"],
            seen=v["seen"]/counts["seen_targets"],
            unseen=(v["sum"]-v["seen"])/(counts["targets"]-counts["seen_targets"]),
            first=v["first"]/counts["responses"],end=v["end"]/counts["responses"],
            macro=float(rates[k].mean()))
    contrasts = compare(rates,24122690 if split=="dev" else 24122691)
    return dict(counts=dict(counts,unique=len(unique),unique_seen=len(unique&seen)),scores=scores,
        comparisons=contrasts,passed=all(c["passed"] for c in contrasts.values())
                                    and scores["primary"]["unseen"]<scores["five"]["unseen"])


def run(repo):
    train = json.loads((HERE/"counts.json").read_bytes())
    weights,seen,receipt = learn(repo)
    t = receipt.pop("cpu_ns")
    train.pop("cpu_ns")
    require(receipt==train,"roster or training drift")
    times = {}
    panels = {}
    for name in ("dev","test"):
        start = time.process_time_ns()
        panels[name] = panel(repo,name,weights,seen)
        times[name] = time.process_time_ns()-start
    start = time.process_time_ns()
    samples = generation(weights["8"],seen)
    times["sample"] = time.process_time_ns()-start
    return dict(training=root(receipt),panels=panels,samples=samples,cpu_ns=dict(times,fit=t),
                passed=all(s["passed"] for s in panels.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
