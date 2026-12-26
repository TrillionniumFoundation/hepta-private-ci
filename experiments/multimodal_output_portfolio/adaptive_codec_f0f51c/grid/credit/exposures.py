"""Build delivered outcomes and frozen last-layer features at the occupied states."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import grading
import holdout as h
import packet
import receiver
import render_selected
import score
import score_rows


HERE=Path(__file__).resolve().parent
SLOTS=tuple(str(i)+"HS" for i in h.SEEDS)
PLAN=HERE/"PLAN_ZH.md"


def version(home,old,name):
    if name not in SLOTS:
        raise ValueError("parent")
    return dict(
        parent=h.read(home/"models.json")["models"][name],protocol=h.locked(home,old),
        slot=name,method=h.rg.sha(PLAN),source=h.rg.sha(Path(__file__)),
    )


def assignments(n):
    # Every recording contributes three weighted rows, in this order.
    req=(2*np.arange(n)[:,None]+np.array([0,1,1])).ravel()
    state=np.tile([0,0,1],n)
    mass=np.tile([1.,.125,.875],n)
    return req,state,mass


def feature(raw,request,seen,model,norm):
    cue=request%2
    view=score_rows.evidence(raw,request//2,cue,seen)
    hiddens=render_selected.trunk(view,model,"H",norm)
    logits=render_selected.words(hiddens,model,cue)
    return view,hiddens[:,-1],logits


def capture(raw,assets,weights,binding,old,cohort):
    norm=h.reference(assets)[1]
    model=receiver.load(weights,binding["parent"])
    root=h.group(raw,assets)
    n=len(raw["labels"])
    req,state,prob=assignments(n)
    features=np.empty((len(req),model["text.weight"].shape[1]))
    logits=np.empty((len(req),4))
    quality=np.empty((len(req),len(grading.FIELDS)))
    sizes=np.empty((len(req),4),dtype=np.int64)
    processed=0
    for d in (0,1):
        rows=np.flatnonzero(state==d)
        for first in range(0,len(rows),32):
            index=rows[first:first+32]
            i=req[index]
            view,z,log=feature(raw,i,d,model,norm)
            emitted=receiver.forward(model,"H",norm,view)
            if not np.allclose(emitted.logits,log,rtol=0,atol=2e-13):
                raise ValueError("different parent prediction")
            recovered,sizes[index]=packet.recover(i%2,packet.render(view,emitted))
            if not np.array_equal(recovered.word,log.argmax(1)):
                raise ValueError("answer")
            features[index]=z
            logits[index]=log
            quality[index]=grading.scores(recovered,grading.Future.from_bank(raw,i//2,i%2))
            processed+=len(i)
    labels=raw["labels"][req//2,req%2]
    if (
        processed!=3*n or not (sizes>0).all()
        or not np.array_equal(logits.argmax(1)==labels,quality[:,0])
        or not np.array_equal(np.bincount(req,weights=prob),np.ones(2*n))
    ):
        raise ArithmeticError("occupation")
    if cohort=="dev":
        measured,note=score.load(old,"dev",binding["slot"],binding["protocol"])
        if (
            binding["parent"]!=note["model"]
            or not np.allclose(quality,measured["quality"][req,state],rtol=0,atol=1e-13)
            or not np.array_equal(measured["sizes"][req,state],sizes)
        ):
            raise ArithmeticError("dev mismatch")
    return dict(
        request=req,seen=state,prob=prob,label=labels,features=features,logits=logits,
        quality=quality,sizes=sizes,**root,
    )


def run(home,old,assets,data,out,name,cohort):
    os.umask(0o077)
    record=out/"states"/(name+"_"+cohort+".json")
    if record.exists():
        raise FileExistsError("occupied states")
    seal=version(home,old,name)
    t=time.perf_counter()
    c=time.process_time()
    raw,info,_=h.rg.roster(data,data/"standardized",h.rg.c.GROUPS[cohort])
    if info!=h.read(h.PANEL)["split"][cohort]:
        raise ValueError("roster")
    x=capture(raw,assets,h.weights(home,assets,name),seal,old,cohort)
    if seal!=version(home,old,name):
        raise ValueError("model drift")
    sha=h.pack(record.with_suffix(".npz"),x)
    result=dict(
        binding=seal,stage=cohort,arrays=h.stamp(x),data=info["sources"],archive=sha,
        files=x["sizes"].size,bytes=int(x["sizes"].sum()),shape=list(x["features"].shape),
        cpu=time.process_time()-c,wall=time.perf_counter()-t,
    )
    print(h.save(record,result),name,cohort,result["shape"],result["files"],round(result["wall"],2))


def load(home,old,out,name,cohort):
    path=out/"states"/(name+"_"+cohort+".json")
    meta=h.read(path)
    if (
        meta["stage"]!=cohort or meta["binding"]!=version(home,old,name)
        or meta["data"]!=h.read(h.PANEL)["split"][cohort]["sources"]
    ):
        raise ValueError("data")
    x=h.bundle(path.with_suffix(".npz"),meta["archive"])
    if h.stamp(x)!=meta["arrays"] or meta["files"]!=x["sizes"].size:
        raise ArithmeticError("rows")
    return x,meta


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("home","old","assets","data","out"):
        p.add_argument(field,type=Path)
    p.add_argument("name",choices=SLOTS)
    p.add_argument("cohort",choices=("train","dev"))
    run(**vars(p.parse_args()))
