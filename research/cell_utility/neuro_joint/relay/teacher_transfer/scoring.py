"""Score the withheld common task keys for each donor pair and its controls."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..reduction.range.codecs import contract
from .fit import params
from .lock import HERE,freeze
from .streams import ARMS,TEACHERS,donors,inventory,target_rows


def predictions(core,states,panel,saved,constants,x):
    out = []
    for seed in SEEDS:
        p,hi = params(saved,constants,seed)
        z,q = core.features(x,p,hi)
        trial = {"base":q}
        for arm in ARMS:
            name = f"{panel}_{seed}_{arm}"
            intercept,rate = states[name+"_controls"]
            trial[arm] = np.clip(q+z@states[name+"_beta"],0.,1.)
            trial[arm+"_intercept"] = np.clip(q+intercept,0.,1.)
            trial[arm+"_constant"] = np.full(len(q),rate)
        out.append(trial)
    return {k:np.stack([r[k] for r in out]) for k in out[0]}


def group(values,ids):
    _,index = np.unique(ids,return_inverse=True)
    return np.bincount(index,weights=values)/np.bincount(index)


def record(pred,y,ids):
    loss = np.mean((pred-y)**2,axis=0)
    hits = np.mean((pred>.5)==y,axis=0)
    rate = np.mean(pred>.5,axis=0)
    avg = np.mean(pred,axis=0)
    brier = group(loss,ids)
    details = {}
    for label,key in enumerate(("reply","call")):
        keep = y==label
        details[key] = None if not keep.any() else dict(
            rows=int(keep.sum()),brier_per_event=float(loss[keep].mean()),
            hit_per_event=float(hits[keep].mean()))
    return brier,dict(brier=float(brier.mean()),hit=float(group(hits,ids).mean()),
                      predicted_calls=float(group(rate,ids).mean()),
                      mean_probability=float(group(avg,ids).mean()),conditional=details)


def compare(data,seed):
    diffs = np.stack([data["pair"]-data[k] for k in ARMS[:2]],axis=1)
    n = len(diffs)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0,n,(10000,n))
    sample = diffs[draws].mean(axis=1)
    intervals = np.quantile(sample,[.025/12,1-.025/12],axis=0)
    return {name:dict(delta=float(diff.mean()),wins=int((diff<0).sum()),
                      ties=int((diff==0).sum()),interval=ci.tolist())
            for name,diff,ci in zip(ARMS[:2],diffs.T,intervals.T,strict=True)}


def summary(pred,y,ids,keep,seed=None):
    y,ids = y[keep],ids[keep]
    if not len(y):
        return None
    losses,metrics = {},{}
    for key,values in pred.items():
        losses[key],metrics[key] = record(values[:,keep],y,ids)
    row = dict(rows=len(y),tasks=len(np.unique(ids)),call_rate=float(group(y,ids).mean()),
               metrics=metrics)
    if seed is not None:
        row["pair_minus_single"] = compare(losses,seed)
    return row


def gates(panels):
    data = [row["primary"] for row in panels.values()]
    effects = [d for r in data for d in r["pair_minus_single"].values()]
    return dict(balanced=all(r["training"]["rows"]%2==0 and not r["roster"]["overlap"]
                             for r in panels.values()),
                pair_vs_base=all(r["metrics"]["pair"]["brier"]<r["metrics"]["base"]["brier"]
                                 for r in data),
                pair_vs_both=all(d["delta"]<0. for d in effects),
                simultaneous=all(d["interval"][1]<0. for d in effects))


def evaluate(archive,relay,reduction,compact,folder):
    folder = Path(folder)
    source,_,saved,constants = freeze(relay,reduction,compact)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"source")
    with np.load(folder/"updates.npz",allow_pickle=False) as f:
        states = {k:f[k] for k in f.files}
    check(stamp(states)==frozen["stamp"],"correction")
    start = perf_counter_ns()
    core = Native()
    timing = dict(compile=perf_counter_ns()-start)
    panels = {}
    for domain in DOMAINS:
        tick = perf_counter_ns()
        rows,roster,audit = inventory(archive,domain,False)
        check(roster==frozen["inventory"][domain]["roster"],"roster")
        timing[domain] = perf_counter_ns()-tick
        for target in TEACHERS:
            tick = perf_counter_ns()
            panel = domain+"_"+target
            details = frozen["panels"][panel]
            check(list(donors(target))==details["donors"],"wrong donors")
            histories = set()
            for donor in donors(target):
                histories.update(states[domain+"_"+donor+"_history"])
            x,y,ids,clean,meta = target_rows(rows[target],histories)
            contract(x)
            pred = predictions(core,states,panel,saved,constants,x)
            main = summary(pred,y,ids,np.ones(len(y),bool),2412905+len(panels))
            sensitivity = summary(pred,y,ids,clean) if (~clean).any() else "identical"
            check(main["rows"]==audit[target]["eligible"] and
                  int(y.sum())==audit[target]["eligible_calls"],"eligibility")
            panels[panel] = dict(**details,roster=roster,target=meta,audit=audit[target],
                                 primary=main,sensitivity=sensitivity)
            timing[panel] = perf_counter_ns()-tick
    timing["total"] = perf_counter_ns()-start
    timing["fit"] = json.loads((folder/"train.json").read_text())
    (folder/"timing.json").write_text(json.dumps(timing,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],panels=panels,gates=gates(panels),draws=10000)


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
