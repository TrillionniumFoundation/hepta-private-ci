"""One path forecast per trial. Group repeated trials by task when scoring."""
import json
from pathlib import Path
import sys

import numpy as np

from .learn import GROUPS, SEEDS, learn
from .numeric import Native
from .source import DOMAINS, END, WORDS, check, read


LABELS = ("prefix1","prefix2","path","brier","last","last_brier")


def brier(p,y):
    check((p>=0).all() and np.allclose(p.sum(axis=1),1.,rtol=0,atol=1e-12),"joint mass")
    return 1+(p*p).sum(axis=1)-2*p[np.arange(len(y)),y]


def prefixes(predicted,actual):
    return np.logical_and.accumulate(predicted==actual,axis=1).astype(float)


def assess(prediction,data):
    targets = data.labels[:,-1]
    x = data.seeds
    out = np.full((len(x),len(LABELS)),np.nan)
    if prediction.joint is not None:
        out[:,:3] = prefixes(WORDS[prediction.best[x]],data.labels)
        out[:,3] = brier(prediction.joint[x],data.paths)
    out[:,4] = prediction.terminal[x]==targets
    out[:,5] = brier(prediction.marginal[x],targets)
    return out


def collapse(rows,keys):
    _,index = np.unique(keys,return_inverse=True)
    total = np.zeros((int(index.max())+1,rows.shape[1]))
    np.add.at(total,index,rows)
    return total/np.bincount(index)[:,None]


def validation(models,data):
    losses = {k:float(collapse(assess(models.policies[f"ward{k}"],data),data.tasks)[:,3].mean())
              for k in GROUPS}
    return min(losses,key=lambda n:(losses[n],n)), {str(k):v for k,v in losses.items()}


def display(values):
    return {key:float(v) for key,v in zip(LABELS,values,strict=True) if np.isfinite(v)}


def compare(data,records,mask,seed=2412632):
    number = int(mask.sum())
    if not number:
        return dict(trials=0,tasks=0)
    keys = data.tasks[mask]
    metrics = {k:collapse(v[mask],keys) for k,v in records.items()}
    reference = metrics["ward8"]
    draw = np.random.default_rng(seed).integers(0,len(reference),(4000,len(reference)))
    intervals = {}
    for k,values in metrics.items():
        delta = reference-values
        samples = delta[draw].mean(axis=1)
        span = {}
        for col in (2,3,4,5):
            if np.isfinite(delta[:,col]).all():
                span[LABELS[col]] = [float(delta[:,col].mean()),
                                     *np.quantile(samples[:,col],[.025,.975]).tolist()]
        intervals[k] = span
    return dict(trials=number,tasks=len(reference),intervals=intervals,
                scores={k:display(v.mean(axis=0)) for k,v in metrics.items()})


def cases(train,data):
    end = data.labels[:,-1]==END
    seen = np.isin(data.paths,train.paths)
    known = np.isin(data.seeds,train.seeds)
    return dict(overall=np.ones(len(end),dtype=bool),
                **{d:data.domains==d for d in DOMAINS},seen=seen,unseen=~seen,
                seen_seed=known,new_seed=~known,ended=end,continuing=~end)


def experiment(train,data,models,selected):
    records = {k:assess(v,data) for k,v in models.policies.items()}
    check(np.array_equal(records["bank"],records["ward8"]),"bank performance changed")
    records["selected"] = records[f"ward{selected}"]
    greedy = np.full_like(records["ward8"],np.nan)
    greedy[:,:3] = prefixes(WORDS[models.greedy[data.seeds]],data.labels)
    records["greedy"] = greedy
    random = np.stack([assess(p,data) for p in models.random])
    records["random_mean"] = random.mean(axis=0)
    masks = cases(train,data)
    views = {k:compare(data,records,mask) for k,mask in masks.items()}
    seeds = {str(k):display(collapse(row,data.tasks).mean(axis=0))
             for k,row in zip(SEEDS,random,strict=True)}
    tests = {}
    for name in ("last","ward64"):
        panel = views["overall"]["intervals"][name]
        tests[name] = dict(improvement=panel["path"][0]>=.01,calibration=panel["brier"][0]<=0,
              domains=all(views[d]["intervals"][name]["path"][0]>=-.02 for d in DOMAINS))
    return dict(views=views,random=seeds,tests=tests,passed=all(all(v.values()) for v in tests.values()))


def information(data):
    inputs = {}
    for d in DOMAINS:
        keys,n = np.unique(data.seeds[data.domains==d],return_counts=True)
        inputs[d] = {str(int(i)):int(k) for i,k in zip(keys,n,strict=True)}
    return dict(coverage=data.audit,input_counts=inputs,
                seeds=len(np.unique(data.seeds)),targets=len(np.unique(data.paths)))


def run(repo,binary):
    train = read(repo,"fit")
    native = Native(binary)
    models = learn(train,native)
    valid = read(repo,"validation")
    selected,losses = validation(models,valid)
    data = read(repo,"evaluation")
    checks = [set(part.tasks) for part in (train,valid,data)]
    check(sum(len(x) for x in checks)==len(set.union(*checks)),"repeated identity")
    return dict(train=information(train),validation=information(valid),evaluation=information(data),
                selected=selected,validation_brier=losses,native=native.audit(),
                model=models.audit,**experiment(train,data,models,selected))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=1,allow_nan=False))
