"""Evaluation-only reader. No training package, optimizer, private prompts or sampling keys."""

import argparse
import os
from pathlib import Path
import time

import grading
import numpy as np
import packet
import receiver
import score_rows

import holdout as h


def copies(raw,assets):
    groups=h.group(raw,assets)
    n=len(groups["root"])
    draft=groups["draft"]
    actual=np.empty((n,4,len(grading.FIELDS)))
    sizes=np.empty((n,4,4),dtype=np.int64)
    for j,ids,cue in score_rows.blocks(n//2,32):
        for d in range(4):
            v=score_rows.evidence(raw,ids,cue,d)
            result=packet.reference(v,draft[j])
            recovered,sizes[j,d]=packet.recover(cue,result)
            if not np.array_equal(recovered.word,draft[j]):
                raise ValueError("copy answer")
            actual[j,d]=grading.scores(recovered,grading.Future.from_bank(raw,ids,cue))
    if not np.all(actual[:,:,0]==actual[:,:1,0]):
        raise ValueError("draft must not depend on observations")
    return {**groups,"quality":actual,"sizes":sizes}


def grade(raw,assets,weights,sha,kind):
    norm=receiver.load(assets/"norm-v1.npz",h.read(h.REF)["normalizer"])
    model=receiver.load(weights,sha)
    d=score_rows.grade(raw,model,kind,norm,files=True,compare=False)
    if not (np.isfinite(d.quality).all() and np.isfinite(d.continuous).all()):
        raise ArithmeticError("performance")
    return {"quality":d.quality,"continuous":d.continuous,"sizes":d.bytes,"words":d.words}


def score(home,assets,metadata,media,workspace,stage,name,confirm):
    release=h.locked(home,workspace)
    if stage=="dev":
        if confirm!=release or (workspace/"policies.json").exists():
            raise ValueError("development identity or already locked")
    elif stage=="final":
        h.validate_plan(workspace)
        if confirm!=h.rg.sha(workspace/"policies.json"):
            raise ValueError("confirm policy lock")
    else:
        raise ValueError("stage")
    if name!="base" and name not in h.SLOTS:
        raise ValueError("model")
    out=workspace/stage
    receipt=out/(name+".json")
    packed=out/(name+".npz")
    if receipt.exists():
        raise FileExistsError("already evaluated")
    raw,info,_=h.rg.roster(metadata,media,h.rg.c.GROUPS[stage])
    if info!=h.read(h.PANEL)["split"][stage]:
        raise ValueError("different cohort")
    begin=time.perf_counter()
    cpu=time.process_time()
    if name=="base":
        model=h.read(h.REF)["gauge"]
        measured=copies(raw,assets)
        if stage=="final":
            lock=h.read(workspace/"counts.json")
            if (
                np.bincount(measured["root"],minlength=4).tolist()!=lock["counts"]
                or h.stamp({"root":measured["root"],"draft":measured["draft"]})!=lock["digests"]
            ):
                raise ValueError("prefix changed")
    else:
        model=h.read(home/"models.json")["models"][name]
        measured=grade(raw,assets,h.weights(home,assets,name),model,name[-2])
    seconds=time.perf_counter()-begin
    compute=time.process_time()-cpu
    size=measured["sizes"]
    if size.shape!=(info["usable"]*2,4,4) or not (size>0).all():
        raise ArithmeticError("media sizes")
    verified=h.pack(packed,measured)
    record=dict(cohort=stage,name=name,model=model,archive=verified,entry=confirm,
                data=info["sources"],files=size.size,bytes=int(size.sum()),
                wall_seconds=seconds,cpu_seconds=compute,sums=h.stamp(measured))
    if h.locked(home,workspace)!=release:
        raise ValueError("changed during evaluation")
    h.save(receipt,record)
    print(stage,name,size.size,int(size.sum()),round(seconds,2),verified,flush=True)


def load(workspace,stage,name,confirm):
    folder=workspace/stage
    note=h.read(folder/(name+".json"))
    if (
        note["cohort"]!=stage or note["name"]!=name or note["entry"]!=confirm
        or note["data"]!=h.read(h.PANEL)["split"][stage]["sources"]
    ):
        raise ValueError("wrong receipt")
    tab=h.bundle(folder/(name+".npz"),note["archive"])
    if (
        h.stamp(tab)!=note["sums"] or tab["sizes"].size!=note["files"]
        or int(tab["sizes"].sum())!=note["bytes"]
    ):
        raise ValueError("row identity")
    return tab,note


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("home","assets","metadata","media","workspace"):
        p.add_argument(key,type=Path)
    p.add_argument("stage",choices=("dev","final"))
    p.add_argument("name",choices=(*h.SLOTS,"base"))
    p.add_argument("confirm")
    os.umask(0o077)
    score(**vars(p.parse_args()))
