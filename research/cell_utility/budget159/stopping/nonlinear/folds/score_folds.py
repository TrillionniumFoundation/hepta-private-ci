"""Rebuild locked fits, then release per-task integer hits and prefix counts."""
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

from train import (ARMS, HERE, assignment, check, design, digest, load_data, run_split,
                   sha, sources, verified, write)
from replay_paths import path


def score_fold(raw,n,k,params,spec):
    from compact import batch
    from optimizers import infer
    held = raw.subset(assignment(n,k)[raw.group]==2)
    data = batch(held,spec["columns"])
    good = {(t,g,i):bool(v) for t,g,i,v in
            zip(held.source,held.group,held.trial,held.success,strict=True)}
    pred = [infer(design(data,arm),params[arm]) for arm in ARMS]
    rows = []
    for g in np.unique(data.group):
        group = []
        for j in range(4):
            mask = (data.group==g)&(data.teacher==j)
            group.append([int(mask.sum()),*[int(np.sum(p[mask]==data.y[mask])) for p in pred]])
        rows.append([int(g),*group])
    trials = []
    for s in data.blocks():
        key = [int(a[s.start]) for a in (data.teacher,data.group,data.trial)]
        if good[tuple(key)]:
            trials.append([*key,int(s.stop-s.start),*[int(path(data.y,p,s)[1]) for p in pred]])
    return dict(hits=rows,success=trials,actions=digest(pred))


def average(xs):
    return sum(xs,F())/len(xs)


def metric(rows,trials,index):
    i = index+1
    teachers = [average([F(r[j][i],r[j][0]) for r in rows]) for j in (1,2,3,4)]
    return dict(teachers=list(map(str,teachers)),old=str(average(teachers[:2])),
                full=sum(t[3]==t[3+i] for t in trials),trials=len(trials),
                prefix=str(average([F(t[3+i],t[3]) for t in trials])))


def contrast(rows,trials,arm,ref):
    i,j = ARMS.index(arm)+1,ARMS.index(ref)+1
    metrics = {}
    for name,src in (("old",(1,2)),("mini",(3,)),("o4",(4,))):
        v = [average([F(r[t][i]-r[t][j],r[t][0]) for t in src]) for r in rows]
        metrics[name] = dict(delta=str(average(v)), minimum=str(min(v)),
                             dropped=str((sum(v)-max(v))/(len(v)-1)),
                             wins=sum(x>0 for x in v),losses=sum(x<0 for x in v))
    full = sum(int(t[3+i]==t[3])-int(t[3+j]==t[3]) for t in trials)
    prefix = average([F(t[3+i]-t[3+j],t[3]) for t in trials])
    return dict(quality=metrics,full=full,prefix=str(prefix),
                passed=min(F(v["delta"]) for v in metrics.values())>=0 and full>=0 and prefix>=0)


def report(parts,clock):
    rows = sorted(r for p in parts for r in p["hits"])
    trials = [t for p in parts for t in p["success"]]
    check([r[0] for r in rows]==list(range(len(rows))),"coverage")
    check(len(trials)==len({tuple(t[:3]) for t in trials}),"duplicate successful episode")
    models = {a:metric(rows,trials,i) for i,a in enumerate(ARMS)}
    comparisons = {}
    for arm,ref in (("temporal","bp130"),("temporal","bp65"),("temporal","lift"),
                    ("frozen","prior"),("frozen","temporal"),("lift","bp65")):
        total = contrast(rows,trials,arm,ref)
        folds = [contrast(p["hits"],p["success"],arm,ref) for p in parts]
        speeds = []
        for c in clock["splits"]:
            speeds.append(median([p[ref]["selected"][0]/p[arm]["selected"][0] for p in c["passes"]]))
        comparisons[arm+"_"+ref] = dict(overall=total,folds=folds,wall_ratios=speeds,
                                        passed=total["passed"] and min(speeds)>1)
    return dict(parts=parts,models=models,comparisons=comparisons)


def main(root):
    ref = verified(root)
    from prefix import DOMAINS
    plan = json.loads((HERE/"folds.json").read_bytes())
    timing = json.loads((HERE/"folds_time.json").read_bytes())
    check(timing["selection"]==sha(HERE/"folds.json") and plan["files"]==sources(), "lock")
    result = dict(selection=timing["selection"],time=sha(HERE/"folds_time.json"),
                  evaluation=sha(HERE/"score_folds.py"),arms=list(ARMS))
    for dom in DOMAINS:
        raw,n,_ = load_data(root,dom)
        parts = []
        for k in range(5):
            spec,_,params = run_split(raw,n,k,dom,ref[dom],1)
            check(spec==plan[dom][k],"changed selection")
            parts.append(score_fold(raw,n,k,params,spec))
            print(dom,k,len(parts[-1]["hits"]),flush=True)
        result[dom] = report(parts,timing[dom])
    write(root/"folds_eval.json",result)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
