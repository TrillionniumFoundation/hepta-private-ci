"""Calendar-replayed, single-trial, locally settled action imitation."""
import json
from pathlib import Path
import sys

import numpy as np

from ..selector import check
from .evaluate import ARMS, execute
from .events import CLOCKS, DOMAINS, records
from .fixture import DEPLOYMENTS, Fixture, input_only, provision


def combine(observations, key):
    rows = [trial["groups"][key] for trial in observations]
    # Reset local policies between trials. Average matched trial results per task.
    check(all(row["starts"] == rows[0]["starts"] for row in rows), "unequal trial task count")
    data = np.stack([row["scores"] for row in rows]).mean(axis=0)
    means = data.mean(axis=0)
    metrics = {k:dict(brier=float(x),hit=float(y)) for k,(x,y) in zip(ARMS,means,strict=True)}
    comparisons = {}
    for i,k in enumerate(ARMS[1:],1):
        delta = data[:,0]-data[:,i]
        comparisons[k] = dict(brier=float(delta[:,0].mean()),hit=float(delta[:,1].mean()),
                              brier_range=[float(delta[:,0].min()),float(delta[:,0].max())],
                              hit_range=[float(delta[:,1].min()),float(delta[:,1].max())])
    diff = data[:,0]-data[:,1]
    limit = 0 if key=="overall" else .001
    passed = ((diff[:,0]<0) if limit==0 else (diff[:,0]<=limit)) & (diff[:,1] >= -.005)
    scores = comparisons["half"]
    ok = (scores["brier"]<0 if limit==0 else scores["brier"]<=limit) and scores["hit"]>=-.005
    weight = {k: float(np.mean([row[k] for row in rows])) for k in ("mean","first","last")}
    return dict(tasks=rows[0]["starts"],metrics=metrics,paired=comparisons,weights=weight,
                through_half=int(passed.sum()),within=ok), passed


def merge(observations):
    groups = {}
    joint = np.ones(DEPLOYMENTS,dtype=bool)
    for key in observations[0]["groups"]:
        groups[key],passed = combine(observations,key)
        if key in ("overall",*DOMAINS):
            joint &= passed
    bound = {}
    for k in observations[0]["bound"]:
        values = [trial["bound"][k] for trial in observations]
        op = min if k.startswith("min") else max if k.startswith("max") else np.mean
        bound[k] = float(op(values))
    return dict(groups=groups,clock=[t["clock"] for t in observations],regret=bound,
                through_half=int(joint.sum()),deployments=DEPLOYMENTS)


def trial(fixture):
    results = {k:execute(fixture,k,True) for k in CLOCKS}
    for d in DOMAINS:
        results[d+"_reset"] = execute(fixture.home(d),"recorded")
    return results


def run(repo):
    models, price = provision(repo)
    streams, audit = records(repo)
    modes = {}
    for name, banks in models.items():
        totals = []
        for series in streams:
            inputs = [e.panel.inputs for e in series]
            candidates = input_only(banks,inputs)
            totals.append(trial(Fixture(tuple(series),tuple(candidates))))
            del candidates
        merged = {key:merge([row[key] for row in totals]) for key in totals[0]}
        primary = merged["recorded"]["groups"]
        passes = all(primary[k]["within"] for k in ("overall",*DOMAINS))
        modes[name] = dict(clocks=merged,passes=passes)
    return dict(regimes=modes,price=price,visibility=audit,passes=all(m["passes"] for m in modes.values()))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
