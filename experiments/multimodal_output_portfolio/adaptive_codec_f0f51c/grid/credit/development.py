"""Rerender all development candidates, select by hard files and price the W heads."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import exposures
import feedback
import fit_words
import holdout as h
import marginal as m
import menu
import outcome_table
import receiver
import score
import settle


def fixed(counts):
    mat=np.zeros((4,9),dtype=np.int64)
    mat[:2,0]=counts[:2]
    mat[2:,1]=counts[2:]
    if sum(counts[:2])!=sum(counts[2:]):
        raise ValueError("questions")
    return {"allocation":dict(
        counts=counts,budget=sum(counts)//2,tickets=[2**32],histograms=[mat.tolist()],
    )}


def realized(base,evaluated,cohort):
    quote=fixed(np.bincount(base["root"],minlength=4).tolist())
    obs=settle.primary(base,evaluated,quote)
    n,u=outcome_table.aggregate(
        base["actor"],base["root"],base["signal"],obs.utility,h.rg.c.GROUPS[cohort]
    )
    return dict(J=float(outcome_table.risk(n.sum(0),u.sum(0))),
                accuracy=float(obs.stats[:,0].mean()),net=float(obs.stats[:,10].mean()))


def calibrated(base,x,changed):
    b,z=base["root"],base["signal"]
    _,_,values=menu.delivered(base["quality"][:,:,:4],x["quality"][:,:,:4])
    p,t=menu.table(b,z,values,unit="rule")
    return feedback.calibrate(base,x,changed,dict(signals=p.tolist(),table=t.tolist()))


def best(rows):
    mapping={"B":"B"}
    for kind in fit_words.KINDS:
        eligible=[k for k in ["B",*(kind+j for j in fit_words.RIDGE)] if rows[k]["eligible"]]
        mapping[kind]=max(eligible,key=lambda k:rows[k]["score"]["J"])
        label=kind+"2"
        mapping[label]=label if rows[label]["eligible"] else "B"
    return mapping


def run(home,old,assets,out,slot):
    t=time.perf_counter()
    c=time.process_time()
    target=out/"development"/slot
    if (target/"evidence.json").exists():
        raise FileExistsError("development replay")
    fit=fit_words.locked(home,old,out,slot)
    dev,_=exposures.load(home,old,out,slot,"dev")
    base,_=score.load(old,"dev","base",fit["binding"]["protocol"])
    raw,info,_=h.rg.roster(assets/"check",assets/"validated",h.rg.c.GROUPS["dev"])
    if info!=h.read(h.PANEL)["split"]["dev"] or any(
        not np.array_equal(dev[k],base[k]) for k in ("root","actor","draft","signal")
    ):
        raise ValueError("different cohort")
    req,state=dev["request"],dev["seen"]
    changed,z=feedback.possible(raw,base["draft"],h.reference(assets))
    if not np.array_equal(z,base["signal"]):
        raise ValueError("disclosure")
    rows={}
    measured={}
    for label,row in fit["variants"].items():
        if "model" not in row:
            if row["eligible"]:
                raise ValueError("missing model")
            rows[label]=dict(eligible=False,reason="no model")
            continue
        path=fit_words.model_path(home,assets,out,slot,label)
        model=receiver.load(path,row["model"])
        actual=score.grade(raw,assets,path,row["model"],"H")
        if label!="B":
            if not np.array_equal(actual["quality"][:,:,1:],measured["B"]["quality"][:,:,1:]):
                raise ArithmeticError("the edit changed other channels")
        stable=m.answer(dev,model)
        if not np.array_equal(stable,actual["words"][req,state]):
            raise ArithmeticError("parent feature replay")
        summary=realized(base,actual,"dev")
        error=max(abs(v-row["dev"][k]) for k,v in summary.items())
        if error>1.e-12:
            raise ArithmeticError(("score mismatch",error))
        image=h.pack(target/(label+".npz"),actual)
        rows[label]=dict(
            model=row["model"],eligible=row["eligible"],score=summary,error=error,archive=image,
            files=actual["sizes"].size,bytes=int(actual["sizes"].sum()),sums=h.stamp(actual),
        )
        measured[label]=actual
        print(slot,label,actual["sizes"].size,flush=True)
    mapping=best(rows)
    prices=calibrated(base,measured[mapping["W"]],changed)
    if fit!=fit_words.locked(home,old,out,slot):
        raise ValueError("fit changed")
    result=dict(
        slot=slot,fit=h.rg.sha(out/"candidates"/slot/"fit.json"),data=info["sources"],
        selected=mapping,rows=rows,source=h.rg.sha(Path(__file__)),prices=prices,
        signals=h.stamp(dict(changed=changed,energy=z)),elapsed=time.perf_counter()-t,
        cpu=time.process_time()-c,settlement=h.rg.sha(Path(settle.__file__)),
        feedback=h.rg.sha(Path(feedback.__file__)),
    )
    print(h.save(target/"evidence.json",result),slot,mapping,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("home","old","assets","out"):
        p.add_argument(field,type=Path)
    p.add_argument("slot",choices=exposures.SLOTS)
    os.umask(0o077)
    run(**vars(p.parse_args()))
