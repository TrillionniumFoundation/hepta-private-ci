"""Exact subgroup expectations for 11 helpers per recipient."""
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from ..context.study_dictionary import load_panel
from ..groups import TYPES
from .counts import encode,trial


def compare(a,b):
    delta = (a-b).mean(axis=0)
    d = delta[:,0]
    idx = np.random.default_rng(241226111).integers(0,len(d),size=(4000,len(d)))
    return dict(brier=float(d.mean()),interval=np.quantile(d[idx].mean(axis=1),[.025,.975]).tolist(),
                hit=float(delta[:,1].mean()))


def summarize(results):
    a = {k:np.stack([r[k] for r in results]) for k in results[0]}
    curve = a["curve"].mean(axis=0)
    changes = a["changes"].sum(axis=0)
    require(changes.sum()==4*11*1024,"edges")
    same,other = float(a["same"].mean()),float(a["other"].mean())
    require(abs(same+other-(curve[0,0]-curve[-1,0]))<1e-12,"Shapley")
    return dict(rows=int(a["judgments"].sum()),curve=curve.tolist(),edges=changes.tolist(),
                monotone_mean=bool((np.diff(curve[:,0])<=1e-12).all()),
                monotone_every_edge=bool(changes[:,2].sum()==0),
                worse=int(changes[:,2].sum()),shapley_same=same,shapley_other=other,
                full_minus_local=compare(a["network"],a["local"]),
                naive_duplicate_minus_local=compare(a["naive"],a["local"]))


def run(archive,folder):
    tasks,_,types = load_panel(archive,folder)
    panels,m = encode(tasks)
    final = {}
    for t,name in enumerate(TYPES):
        cols = np.flatnonzero(types==t)
        distinct,matched = [[trial(panels,m,i,types,match) for i in cols] for match in (False,True)]
        require(all(np.array_equal(a["local"],b["local"]) for a,b in
                    zip(distinct,matched,strict=True)),"receiver")
        report = summarize(distinct)
        coupled = summarize(matched)
        delta = compare(np.stack([v["network"] for v in distinct]),
                        np.stack([v["network"] for v in matched]))
        shifted = {}
        for step in (1,5):
            alt = np.stack([trial(panels,m,i,types,shift=step,full=False) for i in cols])
            shifted[str(step)] = compare(alt[:,1],alt[:,0])
        local = report["full_minus_local"]
        success = (report["monotone_mean"] and delta["interval"][1]<0 and delta["brier"]<0 and
                   local["interval"][1]<0 and local["brier"]<0 and local["hit"]>=0)
        final[name] = dict(disjoint=report,matched=coupled,disjoint_minus_matched=delta,
                           shifted=shifted,passes=success)
    require(sum(v["disjoint"]["rows"] for v in final.values())==11536,"evaluation")
    return dict(results=final,passes=all(s["passes"] for s in final.values()),
                curve_keys=["brier","hit","training_rows"],edge_keys=["better","tied","worse"])


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
