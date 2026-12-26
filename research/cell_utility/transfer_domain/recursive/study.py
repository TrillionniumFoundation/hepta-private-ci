"""Replay the small joint editor on exposed tasks, without touching a live agent."""
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from hia_online.study_pair import blocks
from prefix import Q,DOMAINS,read,split,task_root
from ..freeze import empty_audit,matrix,project
from ..score import read_target,decide,readout
from ..visibility import aligned,visible_groups
from .fit import benchmark,controls

STOPS = (0,4,16,38,76)
NEW = ("gpt","claude","o4")


def original(archive,domain):
    tasks,episodes = read(archive,domain,"o4-mini")
    held = set(split(tasks)[1])
    rows,keys = [],[]
    audit = empty_audit()
    for ep in episodes:
        k = task_root(domain,ep["task_id"])
        if k in held:
            batch = list(project(ep,audit))
            rows += batch
            keys += [k]*len(batch)
    x,y = matrix(rows)
    require(not audit["user_invocations"] and set(keys)==held,"source view")
    return x,y[:,1],np.array(keys)


def collect(archive,folder):
    _,full,anchor,_ = blocks(archive)
    parent = np.asarray(full["pooled"]).T
    raw = visible_groups(folder)
    names = sorted(raw)
    chunks = [tuple(a.astype(float) for a in matrix(raw[k])) if raw[k] else
              (np.empty((0,65)),np.empty((0,2))) for k in names[:76]]
    panels = {d:original(archive,d) for d in DOMAINS}
    early = {}
    for teacher in NEW:
        episodes,_ = read_target(folder,teacher)
        view,y,ids,_ = aligned(episodes)
        require(sorted(set(ids))==names,"target cohort")
        x = view["agent"]
        test = np.isin(ids,names[76:])
        panels[teacher] = x[test],y[test],ids[test]
        early[teacher] = x[~test],y[~test],ids[~test]
    require(anchor.shape==(7725,65) and parent.shape==(65,2),"anchor")
    return anchor.astype(float),parent,chunks,panels,early


def scores(z,y):
    pred = decide(z)
    return np.c_[(np.clip(z[:,1]/Q,0,1)-y)**2,pred==y,pred<0]


def evidence(record):
    risk,hits,ties = record.mean(axis=0)
    return dict(brier=float(risk),hit=float(hits),tie=float(ties))


def compare(panel,heads,live=False):
    x,y,keys = panel
    labels = sorted(set(keys))
    ids = [np.flatnonzero(keys==k) for k in labels]
    if live:
        require(len(ids)==76,"prequential")
        z = np.empty((len(x),2),dtype=np.int64)
        for i,ii in enumerate(ids):
            z[ii] = x[ii]@heads[i]
    else:
        z = x@heads
    data = scores(z,y)
    return np.array([data[ii].mean(axis=0) for ii in ids])


def paired(diff,draw):
    dist = diff[draw].mean(axis=1)
    return dict(mean=float(diff.mean()),ci=np.quantile(dist,[.025,.975]).tolist())


def pooled(summary):
    # Count the three assistants of a telecom task with combined weight one.
    result = {}
    for cohort,names in [("original",DOMAINS),("transfer",NEW),("all",(*DOMAINS,*NEW))]:
        weights = {key:summary[key]["tasks"]/(3 if key in NEW else 1) for key in names}
        total = sum(weights.values())
        scores = {}
        for model in summary["gpt"]["runs"]:
            scores[model] = {}
            for step in STOPS:
                scores[model][str(step)] = {metric:sum(
                    summary[k]["runs"][model][str(step)][metric]*weights[k]
                    for k in names)/total for metric in ("brier","hit","tie")}
        result[cohort] = dict(tasks=round(total),scores=scores)
    return result


def evaluate(panels,early,models,binary):
    rng = np.random.default_rng(24122673)
    summary,stream = {},{}
    draws = {}
    checks = {}
    for name,panel in panels.items():
        x,_,ids = panel
        n = len(set(ids))
        draw = draws.setdefault(n,rng.integers(0,n,(4000,n)))
        final = {}
        runs = {}
        for model,w in models.items():
            curve = {}
            for stop in STOPS:
                arr = compare(panel,w[stop])
                curve[str(stop)] = evidence(arr)
            final[model] = arr
            runs[model] = curve
        # Cross-check final assisted scores via the pinned native integer readout.
        z = readout(binary,[models["soft"][-1].T.tolist()],x)
        require(np.array_equal(z,x@models["soft"][-1]),"native final")
        effects = {}
        for model,arr in final.items():
            diff = arr-final["source"]
            effects[model] = dict(brier=paired(diff[:,0],draw),hit=paired(diff[:,1],draw))
        d = effects["soft"]
        checks[name] = (d["brier"]["ci"][1]<=.005 and d["hit"]["mean"]>=-.005
                        if name in DOMAINS else d["brier"]["ci"][1]<0 and d["hit"]["mean"]>=0)
        summary[name] = dict(tasks=n,steps=len(x),runs=runs,vs_source=effects)
    for name,panel in early.items():
        stream[name] = dict(steps=len(panel[0]),tasks=len(set(panel[2])),models={
            k:evidence(compare(panel,w,True)) for k,w in models.items()})
    return dict(holdout=summary,pooled=pooled(summary),prequential=stream,checks=checks,passed=all(checks.values()))


def run(archive,folder,binary):
    anchor,parent,chunks,panels,early = collect(archive,folder)
    models,span = controls(anchor,parent,chunks)
    queries = np.vstack([a[0] for a in list(panels.values())+list(early.values())])
    timing = benchmark(anchor,parent,chunks,queries)
    evidence = evaluate(panels,early,models,binary)
    return dict(evidence,rank=span,rows=[len(a) for a,b in chunks],benchmark=timing)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
