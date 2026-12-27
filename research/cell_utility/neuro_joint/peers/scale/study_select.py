import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from ..context.study_dictionary import load_panel
from ..groups import TYPES
from .counts import encode
from .select import evaluate
from .study import compare


def analyze(inputs):
    records,matrices,radii = zip(*inputs,strict=True)
    m = sum(matrices)
    require(m.sum()==45056,"candidate count")
    out = {}
    for k in records[0]:
        items = [z[k] for z in records]
        a = np.stack([p["tasks"] for p in items])
        val = float(np.mean([p["valid"] for p in items]))
        brier,hit = a.mean(axis=(0,1))
        d = [p["degree"] for p in items]
        entry = dict(brier=float(brier),hit=float(hit),valid=val,
                     degree=dict(min=min(d),max=max(d),mean=float(np.mean(d))))
        for key in ("local","full"):
            b = np.stack([z[key]["tasks"] for z in records])
            entry["minus_"+key] = compare(a,b)
        if k!="oracle":
            entry["optimism"] = float(np.mean([z["local"]["valid"] for z in records])
                                      -val+entry["minus_local"]["brier"])
        if "matches" in items[0]:
            entry.update(same=sum(p["matches"] for p in items),
                         fixed=sum(p["unchanged"] for p in items),
                         shared_edges=sum(p["shared"] for p in items))
        out[k] = entry
    g = out["greedy"]
    passed = (g["degree"]["mean"]<=2 and g["minus_local"]["hit"]>=0 and
              all(g[k]["interval"][1]<0 and g[k]["brier"]<0 for k in ("minus_local","minus_full")))
    return dict(arms=out,signs=m.tolist(),agreement=float(np.trace(m)/m.sum()),
                radius=radii[0],passes=passed)


def run(archive,folder):
    tasks,_,types = load_panel(archive,folder)
    panels,m = encode(tasks)
    original = json.loads(Path(__file__).with_name("results.json").read_bytes())
    results = {}
    for k,name in enumerate(TYPES):
        collection = {}
        for shift in (0,1,5):
            r = analyze([evaluate(panels,m,i,shift) for i in np.flatnonzero(types==k)])
            prior = original["results"][name]
            control = (prior["shifted"][str(shift)] if shift else
                       prior["disjoint"]["full_minus_local"])
            actual = r["arms"]["full"]["minus_local"]
            for key,expected in control.items():
                require(np.allclose(actual[key],expected,atol=1e-13,rtol=0),"parent mismatch")
            collection[str(shift)] = r
        results[name] = collection
    return dict(results=results,passes=all(r["0"]["passes"] for r in results.values()))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
