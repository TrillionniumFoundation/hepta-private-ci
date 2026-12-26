"""Empirical distribution oracles, never fitted or used for model selection."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from ..horizon.cuts import read
from ..position.study import signals,supply
from ..source import DOMAINS,WORDS,check
from ..suffix.study import subset


HERE = Path(__file__).parent
K = len(WORDS)
TAGS = ("g9_q16_b0","g4_q16_b0","g4_q5_b0","g4_q5_b6")


def weights(tasks):
    _,ids,n = np.unique(tasks,return_inverse=True,return_counts=True)
    return 1/(n[ids]*len(n))


def empirical(labels,w):
    counts = np.bincount(labels,weights=w,minlength=K)
    return counts/counts.sum()


def oracle(keys,labels,w):
    partitions = defaultdict(list)
    for j,k in enumerate(keys):
        partitions[k].append(j)
    hit,brier,singletons = 0.,0.,0.
    for rows in partitions.values():
        p = empirical(labels[rows],w[rows])
        mass = w[rows].sum()
        hit += mass*p.max()
        brier += mass*(1-p@p)
        if len(rows)==1:
            singletons += mass
    return dict(cells=len(partitions),singleton_trial_mass=float(singletons),
                hit_ceiling=float(hit),error_floor=float(1-hit),brier_floor=float(brier))


def compare(p,priors):
    arms = {}
    for name,q in priors.items():
        check(q.shape[1]==len(p) and np.allclose(q.sum(axis=1),1),"invalid prior")
        top = (q>=q.max(axis=1,keepdims=True)-1e-15).argmax(axis=1)
        hit = p[top]
        brier = 1+(q*q).sum(axis=1)-2*(q@p)
        regret = ((q-p)**2).sum(axis=1)
        check(np.allclose(brier,1-p@p+regret,rtol=0,atol=1e-13),"Brier identity")
        best_two = np.sort(q,axis=1)[:,-2:]
        row = dict(hit=float(hit.mean()),brier=float(brier.mean()),
                   hit_regret=float(p.max()-hit.mean()),brier_regret=float(regret.mean()),
                   margin=float((best_two[:,1]-best_two[:,0]).mean()),
                   unique_tops=len(set(top)),optimal_rate=float((hit>=p.max()-1e-15).mean()))
        if name==TAGS[-2]:
            baseline = int(top[0])
        if name==TAGS[-1]:
            changed = top!=baseline
            delta = hit-p[baseline]
            row.update(change=float(changed.mean()),
                       changed_hit=float(hit[changed].mean()) if changed.any() else None,
                       improved=float(np.maximum(delta,0).mean()),
                       lost=float(np.maximum(-delta,0).mean()))
            check(abs(row["hit"]-p[baseline]-row["improved"]+row["lost"])<1e-13,
                  "top-change identity")
        arms[name] = row
    return arms


def run(repo):
    tables = [supply(repo,d)[0] for d in DOMAINS]
    priors = {name:signals(tables,*config)[0] for name,config in zip(TAGS,
                ((9,16,0),(4,16,0),(4,5,0),(4,5,6)),strict=True)}
    panel = read(repo,"evaluation",True)[5]
    w = weights(panel.tasks)
    d = panel.domains
    combos = dict(global_constant=[0]*len(d),domain=d,
                  last_category=[(k,x[-1][-1]//8) for k,x in zip(d,panel.inputs,strict=True)],
                  last_symbol=[(k,x[-1][-1]) for k,x in zip(d,panel.inputs,strict=True)],
                  history=[(k,x[-1]) for k,x in zip(d,panel.inputs,strict=True)])
    limits = {k:oracle(keys,panel.paths,w) for k,keys in combos.items()}
    old = json.loads((HERE.parent/"position"/"results.json").read_text())
    details = {}
    for j,name in enumerate(DOMAINS):
        t = subset(panel,[name])
        p = empirical(t.paths,weights(t.tasks))
        rows = compare(p,{k:q[j] for k,q in priors.items()})
        details[name] = dict(tasks=len(set(t.tasks)),ceiling=float(p.max()),
                             floor=float(1-p@p),arms=rows)
    totals = {}
    for tag in TAGS:
        values = {}
        for metric in ("brier","hit","hit_regret","brier_regret"):
            values[metric] = sum(v["tasks"]*v["arms"][tag][metric] for v in details.values())/len(set(panel.tasks))
        for metric in ("hit","brier"):
            old_value = old["fresh"]["panels"]["0"][tag]["overall"][metric]
            check(abs(values[metric]-old_value)<1e-13,"prior score drift")
        totals[tag] = values
    deltas = {tag:{key:totals[tag][key]-totals[previous][key] for key in ("hit","brier")}
              for previous,tag in zip(TAGS,TAGS[1:])}
    return dict(limits=limits,domains=details,totals=totals,deltas=deltas,
                trials=len(panel.ids),roster=len(panel.roster),tasks=len(set(panel.tasks)))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
