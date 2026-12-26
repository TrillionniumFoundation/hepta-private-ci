"""Decompose every lost prediction using a hindsight ceiling, not a trained classifier."""
from collections import defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np
import feature_gap_fit as fit
from feature_gap_fit import CODES,BUDGETS,e,es,t,td,modes,require


def ceiling(x,y,k):
    packed = np.packbits(x,axis=1)
    _,ix,inverse = np.unique(packed,axis=0,return_index=True,return_inverse=True)
    ok = y<k
    table = np.zeros((len(ix),k),np.int64)
    np.add.at(table,(inverse[ok],y[ok]),1)
    top = int(table.max(axis=1).sum())
    missing = int((~ok).sum())
    return ix,inverse,dict(missing=missing,ceiling=top,ambiguity=len(y)-missing-top)


def predict(x,w):
    require(x.shape[1]==w.shape[0] and len(w)<=413 and
            np.max(np.abs(w))<=8*t.prefix.Q and x.min()>=0 and x.max()<=1,"exact product")
    pred = (x.astype(float)@w.astype(float)).argmax(1)
    require(np.array_equal(pred[::79],(x[::79]@w).argmax(1)),"integer parity")
    return pred


def one(rows,model,metric):
    labels,remap,heads = model
    earlier,changed = (fit.design(rows,m) for m in ({},remap))
    names = {tag:i for i,tag in enumerate(labels)}
    k = len(labels)
    y = np.asarray([names.get(p.event.name,k) for p in rows])
    out = {}
    reference = None
    for code in CODES:
        matrix = fit.select(changed if "C" in code else earlier,code)
        ix,inv,stats = ceiling(matrix,y,k)
        z = predict(matrix[ix],heads[code])[inv]
        ok = z==y
        if reference is None:
            reference = z
        h = int(ok.sum())
        require(h<=stats["ceiling"],"ceiling")
        stats.update(hits=h,balanced=metric(ok),distance=stats["ceiling"]-h,
                     unknown=int((y>=14).sum()),new_hits=int((ok&(y>=14)).sum()),
                     wrong_call=int(((y==0)&(z!=0)).sum()),missed=int(((y>0)&(z==0)).sum()),
                     change=int((z!=reference).sum()),lost=int(((reference==y)&~ok).sum()),
                     fixed=int(((reference!=y)&ok).sum()),n=len(y),parameters=heads[code].size,
                     histories=len(ix))
        out[code] = stats
    return out


def aggregate(folds,divisor):
    return {code:{key:sum((x[code][key] for x in folds),F())/
                  (len(folds) if key in ("balanced","parameters") else divisor)
                  for key in folds[0][code]} for code in CODES}


def panel(data,studies,models):
    groups = defaultdict(list)
    for target in e.TARGETS:
        bank = data[target]
        for topic,study in studies.items():
            rows = [p for k in sorted(study.blocks[2]) for j in range(4) for p in bank[k,j]]
            metric = es.task_weights(study,[p.step for p in rows])
            for b in BUDGETS:
                for recipe in e.RECIPES:
                    stats = one(rows,models[topic,target,b,recipe],metric)
                    key = str(b)+"/"+("mixed" if recipe in ("even","odd") else recipe)
                    groups[key].append(stats)
    return {key:aggregate(seq,2 if key.endswith("mixed") else 1) for key,seq in groups.items()}


def factorial(group):
    margins = {}
    for factor in "COT":
        links = [(key,"".join(sorted(("" if key=="base" else key)+factor)))
                 for key in CODES if factor not in key]
        require(len(links)==4,"four edges")
        margins[factor] = {k:sum((group[b][k]-group[a][k] for a,b in links),F())/4
                           for k in group["base"]}
    return margins


def run(tele,folder):
    registration,studies,models = fit.bind(tele,folder)
    require(registration==json.loads((modes.HERE/"feature_gap_lock.json").read_bytes()),"frozen fits")
    old = json.loads((modes.HERE/"expand_score.json").read_bytes())
    archive = {}
    index = modes.sources()
    for domain in modes.DOMAINS:
        for mode in ("no-user","no-user-op"):
            panel_id = domain+"_"+mode
            records = {n:fit.read(folder,index[domain,mode,n],n) for n in e.TARGETS}
            bundle = panel(records,studies,models)
            for setting,scores in bundle.items():
                ref = old["sets"][panel_id]["values"][setting]["declared"]
                observed = scores["base"]
                require(all(a==F(b) for a,b in zip([observed["balanced"],observed["hits"],
                         observed["new_hits"]],ref[:3])),"baseline")
            archive[panel_id] = bundle
    means = {setting:aggregate([p[setting] for p in archive.values()],1)
             for setting in next(iter(archive.values()))}
    differences = {k:factorial(v) for k,v in means.items()}
    primary = means["32/mixed"]
    passed = all(primary["COT"][key]>primary["base"][key] for key in ("balanced","new_hits"))
    return es.st.clean(dict(means=means,panels=archive,edges=differences,primary=passed,production=False))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:3])),sort_keys=True,separators=(",",":")))
