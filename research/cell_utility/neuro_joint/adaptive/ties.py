"""Sensitivity to tie breaks in graph discovery, with identical training objectives."""
from collections import Counter
from itertools import combinations
import json
from math import prod
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from hia_online.joint import native_joint
from hia_online.study_pair import score
from hia_online.study_joint import moments
from prefix import root
from transfer_domain.score import read_target
from .compare import HERE,edge_map,rows,source
from .intervene import extract


def tied_graphs(episodes):
    table = np.zeros((64,64),dtype=np.int64)
    freq = np.zeros(64,dtype=np.int64)
    for episode in episodes:
        x = np.asarray(episode["features"])
        table += x[1:].T@x[:-1]
        freq += x[:-1].sum(axis=0)
    np.fill_diagonal(table,0)
    tied = [np.flatnonzero(r==r.max()).tolist() if r.max() else [] for r in table]
    choices = dict(learned=edge_map(episodes),upper=[t[-1] if t else None for t in tied])
    choices["rare"] = [min(t,key=lambda i:(freq[i],i)) if t else None for t in tied]
    for s in range(8):
        choices["priority-"+str(s)] = [min(t,key=lambda i:root(["edge-diagnostic-v1",s,j,i]))
                                      if t else None for j,t in enumerate(tied)]
    report = {}
    optimum = int(table.max(axis=1).sum())
    for k,c in choices.items():
        total = int(sum(table[j,i] for j,i in enumerate(c) if i is not None))
        require(total==optimum,"lost tie")
        freq_map = Counter(i for i in c if i is not None)
        report[k] = dict(sum=total,distinct=len(freq_map),largest=max(freq_map.values(),default=0),
                         bit8=freq_map[8],changed=sum(u!=v for u,v in zip(choices["learned"],c)))
    return choices,dict(choice_histogram=dict(Counter(str(len(t)) for t in tied)),
                        num_maximizers=str(prod(len(t) or 1 for t in tied)),objective=optimum,
                        maps=report)


def spread(pred,stats,n):
    flips = np.array([int((pred[a]!=pred[b]).sum()) for a,b in combinations(pred,2)])
    return dict(n=n,comparisons=len(flips),identical=int((flips==0).sum()),
                smallest=int(flips.min()),median=float(np.median(flips)),largest=int(flips.max()),
                unstable=int((np.ptp(np.stack(list(pred.values())),axis=0)>0).sum()),
                hit_range=[f(s["hit"] for s in stats.values()) for f in (min,max)],
                balanced_range=[f(s["balanced"] for s in stats.values()) for f in (min,max)])


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    seq,y = source(archive)
    maps,graph = tied_graphs(seq)
    x,audit = extract(seq,maps,bin_dir/"ties")
    t = {k:moments(u,np.eye(2,dtype=np.int64)[y]) for k,u in x.items()}
    t["pooled"] = t.pop("learned")
    heads,info = native_joint(chain,toolchain,compiler,t)
    heads["learned"] = heads.pop("pooled")
    original = json.loads((HERE/"results.json").read_bytes())
    require(root(maps["learned"])==original["edge_inventory"],"original topology")
    panels = {}
    for teacher in ("gpt","o4"):
        eps,_ = read_target(folder,teacher)
        seq,labels,_ = rows(eps,"telecom",teacher)
        x,control = extract(seq,maps,bin_dir/"ties")
        arms = {}
        for phase in ("refit","fixed"):
            pred,stats = {},{}
            for k,u in x.items():
                w = heads[k if phase=="refit" else "learned"]
                s = score(bin_dir/"replay",u,np.array(labels),w.T)
                if k=="learned":
                    require(s==original["panels"][teacher]["stats"]["learned"],"changed baseline")
                pred[k] = np.sign(u@(w[:,1]-w[:,0]))
                balanced = sum(a/b for a,b in zip(s["per_class"],s["counts"]))/2
                stats[k] = dict(s,balanced=balanced,flips=int((pred[k]!=pred["learned"]).sum()))
            arms[phase] = dict(stats=stats,spread=spread(pred,stats,len(labels)))
        panels[teacher] = dict(activation=control,arms=arms)
    return dict(panels=panels,topology=graph,solver=info,training=audit)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
