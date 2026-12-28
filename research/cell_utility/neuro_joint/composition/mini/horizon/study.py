"""Finite empirical information ceilings and noisy early stopping coverage."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from ..numeric import Native
from ..source import DOMAINS, END, WORDS, check
from ..study import collapse
from .cuts import CUTS, ledger, levels, read
from .predict import error, original, predictions, select, train


def bounds(keys,y,tasks,seen):
    # The scorer may inspect labels. These estimates never reach the predictors.
    unique,ids,sizes = np.unique(tasks,return_inverse=True,return_counts=True)
    w = 1./(len(unique)*sizes[ids])
    mass,owners,counts = defaultdict(lambda:defaultdict(float)),defaultdict(set),defaultdict(int)
    new = 0
    for x,label,key,value in zip(keys,y,tasks,w,strict=True):
        mass[x][int(label)] += value
        counts[x] += 1
        owners[x].add(key)
        new += int(x not in seen)
    hit,loss = 0.,0.
    for row in mass.values():
        m = sum(row.values())
        hit += max(row.values())
        loss += m-sum(q*q for q in row.values())/m
    return dict(hit_max=hit,brier_min=max(loss,0.),groups=len(mass),
                single_task_groups=sum(len(t)==1 for t in owners.values()),
                single_task_trials=sum(counts[k] for k,t in owners.items() if len(t)==1),
                max_trials=max(counts.values()),unseen_trials=new)


def retrospective(data,fit,mask):
    options = {}
    for i,name in enumerate(levels(data.k)):
        def view(panel,domain=False):
            return [(d,item[i]) if domain else item[i]
                    for d,item in zip(panel.domains,panel.inputs,strict=True)]
        def measure(domain):
            keys = [x for x,take in zip(view(data,domain),mask,strict=True) if take]
            return bounds(keys,data.paths[mask],data.tasks[mask],set(view(fit,domain)))
        options[name] = measure(False)
        if name in ("pair","rich"):
            options[name+"_with_domain"] = measure(True)
    return options


def interval(z):
    rng = np.random.default_rng(2412633)
    sample = rng.integers(0,len(z),(4000,len(z)))
    return [float(z.mean()),*np.quantile(z[sample].mean(axis=1),[.025,.975]).tolist()]


def compare(data,fit,outputs,mask,roster):
    if not mask.any():
        return dict(trials=0,population=roster)
    tasks = data.tasks[mask]
    stats,diffs = {},{}
    for name,o in outputs.items():
        rows = error(o,data.paths)[mask]
        active = collapse(rows,tasks)
        population = rows[:,0].sum()/roster
        stats[name] = dict(hit=float(active[:,0].mean()),brier=float(active[:,1].mean()),
                           population_hit=float(population))
        if name in ("full_best","pair_best"):
            diffs[name] = active
    delta = diffs["full_best"]-diffs["pair_best"]
    limits = retrospective(data,fit,mask)
    for name,v in stats.items():
        feature = dict(copy="last",pair_best="pair",full_best="rich",
                       direct="pair",ward="pair").get(name,name)
        oracle = limits[feature]
        check(v["hit"]<=oracle["hit_max"]+1e-12 and v["brier"]>=oracle["brier_min"]-1e-12,
              "violated representation ceiling")
    return dict(trials=int(mask.sum()),tasks=len(delta),population=roster,
                hit_difference=interval(delta[:,0]),brier_difference=interval(delta[:,1]),
                scores=stats,oracle=limits)


def measure(fit,valid,data,outputs,chosen,scores,shared_ids):
    domains = data.domains
    groups = {}
    for key in ("overall",*DOMAINS):
        mask = np.array([key in ("overall",d) for d in domains])
        n = sum(key in ("overall",d) for d,_,_ in data.roster)
        groups[key] = compare(data,fit,outputs,mask,n)
    common = np.array([i in shared_ids for i in data.ids])
    groups["common"] = compare(data,fit,outputs,common,int(common.sum()))
    for name,part in (("end",WORDS[data.paths][:,-1]==END),("nonend",WORDS[data.paths][:,-1]!=END)):
        groups[name] = compare(data,fit,outputs,part,int(part.sum()))
    overall = groups["overall"]
    paired = overall["scores"]
    tests = dict(material=overall["hit_difference"][0]>=.01,
                 brier=overall["brier_difference"][0]<=0.,
                 domains=all(groups[d]["hit_difference"][0]>=-.02 for d in DOMAINS),
                 population=paired["full_best"]["population_hit"]>=paired["pair_best"]["population_hit"])
    names = levels(data.k)
    selected = {k:[names[h],a] for k,(h,a) in chosen.items()}
    validation = {f"{names[h]}_{a}":s for (h,a),s in scores.items()}
    return dict(inventory=dict(fit=ledger(fit),validation=ledger(valid),evaluation=ledger(data)),
                selected=selected,validation=validation,panels=groups,tests=tests,
                passed=all(tests.values()))


def run(repo,binary):
    fit = read(repo,"fit",True)
    valid = read(repo,"validation",True)
    native = Native(binary)
    models = {}
    for k in CUTS:
        tables = train(fit[k])
        legacy = original(fit[k],native)
        chosen,scores = select(tables,valid[k])
        models[k] = tables,legacy,chosen,scores
    hidden = read(repo,"evaluation",False)
    forecasts = {k:predictions(*models[k][:3],hidden[k]) for k in CUTS}
    released = read(repo,"evaluation",True)
    same = set(released[8].ids)
    report = {}
    for k in CUTS:
        sample = released[k]
        check(sample.ids==hidden[k].ids and sample.inputs==hidden[k].inputs,"suffix changed prefix")
        parties = [set(item.tasks) for item in (fit[k],valid[k],sample)]
        check(sum(map(len,parties))==len(set.union(*parties)),"task overlap")
        report[str(k)] = measure(fit[k],valid[k],sample,forecasts[k],*models[k][2:],same)
    return dict(results=report,passed=report["5"]["passed"],native=native.audit())


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,sort_keys=True,allow_nan=False))
