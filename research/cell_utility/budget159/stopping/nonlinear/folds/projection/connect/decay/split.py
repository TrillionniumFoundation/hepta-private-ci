"""Refine the posterior fold ceiling by retaining external and original sources separately."""
import json
from pathlib import Path
import sys
import numpy as np
from fit import HERE,build,fingerprint,need,train,sha,write
from oracle import KEYS,REF,product


def by_source(panel,widths,doc):
    p = panel[0][0]
    predictions = np.full((9,len(p.y)),-1)
    masks = []
    for _,_,ix,x,channels,weights,_ in panel:
        masks.append(ix)
        z = build(x,widths,channels)
        for j,w in enumerate(weights):
            predictions[j,ix] = (z@w).argmax(axis=1)
    need(len(masks)==5 and np.all(np.sum(masks,axis=0)==1))
    for i,row in enumerate(predictions):
        need(fingerprint(row)==doc["digest"]["p"+str(i)])
    good = predictions==p.y
    extra = [np.sum(good[:,m&(p.source==3)],axis=1).tolist() for m in masks]
    for i,total in enumerate(np.sum(extra,axis=0)):
        need(total==doc["sources"][3]["p"+str(i)]["correct"])
    return extra


def full(doc,old,extra):
    choices = np.array(list(product(range(9),repeat=5)),dtype=int)
    target = [max(old["all"][k][m] for k in REF)+int(m!="correct") for m in KEYS]
    target.extend([max(old["sources"][3][k]["correct"] for k in REF),
                   max(old["all"][k]["correct"]-old["sources"][3][k]["correct"] for k in REF)])
    cube = np.array([[[f["p"+str(i)][k] for k in KEYS]+
                      [x[i],f["p"+str(i)]["correct"]-x[i]] for i in range(9)]
                      for f,x in zip(doc["folds"],extra,strict=True)])
    totals = sum(cube[j,choices[:,j]] for j in range(5))
    ok = totals>=target
    witnesses = np.flatnonzero(ok.all(axis=1))
    best = {}
    for j,name in enumerate([*KEYS,"external","original"]):
        acceptable = np.flatnonzero(np.delete(ok,j,axis=1).all(axis=1))
        if len(acceptable):
            k = acceptable[np.argmax(totals[acceptable,j])]
            best[name] = dict(count=len(acceptable),numbers=totals[k].tolist(),policy=choices[k].tolist())
    return dict(external=extra,required=target,count=len(choices),basic=int(ok[:,:3].all(axis=1).sum()),
                ceiling=totals.max(axis=0).tolist(),feasible=len(witnesses),conditional=best,
                witnesses=choices[witnesses].tolist())


if __name__=="__main__":
    root,folder = [Path(v).resolve() for v in sys.argv[1:]]
    registry,_,panels,widths = train(root,folder,True)
    need(registry==json.loads((HERE/"decay.json").read_bytes()))
    old = json.loads((HERE.parent/"longer/three_eval.json").read_bytes())
    scores = json.loads((HERE/"decay_eval.json").read_bytes())
    check = json.loads((HERE/"oracle.json").read_bytes())
    report = dict(pins={f:sha(HERE/f) for f in ("oracle.json","decay_eval.json","split.py","decay.json")})
    for domain,panel in panels.items():
        extra = by_source(panel,widths,scores[domain])
        r = report[domain] = full(scores[domain],old[domain],extra)
        need(r["basic"]==check[domain]["feasible"])
        print(domain,r["ceiling"],r["basic"],r["feasible"],flush=True)
    write(root/"decay_split.json",report)
