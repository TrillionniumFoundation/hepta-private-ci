"""Counts separate action hits from silence, tool mistakes, invalid IDs and per-source effects."""
import json
import sys
from pathlib import Path
import numpy as np

from fit import HERE, METHODS, MODES, assignment, need, sha, study, write
from scale import counts


def assess(data,n,x,modes,ids,parts,model):
    groups = np.unique(np.column_stack((data.source,data.group,data.trial)),axis=0,return_inverse=True)[1].ravel()
    decode = np.full(len(model.unembed),-1)
    decode[ids] = np.arange(len(ids))
    predictions = dict(reply=np.zeros_like(data.y),bits=np.full_like(data.y,-2))
    shifted = {}
    for mode in MODES:
        for m in METHODS:
            name = mode+"_"+m
            predictions[name] = np.full_like(data.y,-2)
            shifted[name] = 0
    covered = np.zeros(len(data.y),int)
    for k,fit in enumerate(parts):
        use = assignment(n,k)[data.group]==2
        covered[use] += 1
        predictions["bits"][use] = (x[use]@fit["bits"]).argmax(axis=1)
        for mode,(key,h) in modes.items():
            for m,(d,w) in fit[mode].items():
                name = mode+"_"+m
                masked = ((h[use]+key[use]@d)@model.unembed[ids].T).argmax(axis=1)
                raw = decode[model.logits(h[use]+key[use]@w).argmax(axis=1)]
                predictions[name][use] = raw
                shifted[name] += int(np.sum(raw!=masked))
    need(np.all(covered==1) and all(np.all(r>=-1) for r in predictions.values()))
    def report(mask):
        return {k:counts(v[mask],data.y[mask],groups[mask]) for k,v in predictions.items()}
    return dict(all=report(covered==1),different=shifted,
                source=[report(data.source==t) for t in range(4)],
                folds=[report(assignment(n,k)[data.group]==2) for k in range(5)])


def main(root,folder):
    spec,timing,table,model = study(root,folder)
    need(spec==json.loads((HERE/"var_train.json").read_bytes()))
    old = json.loads((HERE.parent/"projection_eval.json").read_bytes())
    out = dict(pins={p:sha(HERE/p) for p in ("assess.py","var_train.json","../projection_eval.json")})
    for dom,values in table.items():
        r = assess(*values,model)
        for m in ("bp","direct"):
            for previous,current in zip(old[dom]["folds"],r["folds"],strict=True):
                row = previous["methods"]["protected_"+m]
                measured = current["bytes_"+m]
                need(measured["correct"]==row["actions"] and measured["exact"]==row["exact"])
        for key in ("source","folds"):
            for m,summary in r["all"].items():
                for counter,n in summary.items():
                    need(n==sum(p[m][counter] for p in r[key]))
        out[dom] = r
    write(root/"var_eval.json",out)
    write(root/"var_clock2.json",timing)


if __name__=="__main__":
    main(*[Path(s).resolve() for s in sys.argv[1:]])
