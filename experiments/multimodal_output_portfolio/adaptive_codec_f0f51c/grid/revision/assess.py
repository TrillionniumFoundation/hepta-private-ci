"""Post-lock grading on a disjoint recording panel with all four file types."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import feedback
import holdout as h
import policy_lock as policy
import recordings
import score

ADMISSION=Path(__file__).resolve().with_name("admission_v1.json")
SCHEDULE=("base",*policy.SLOTS)


def load(out,name,version):
    if name not in SCHEDULE:
        raise ValueError("candidate")
    folder=out/"evaluated"
    meta=h.read(folder/(name+".json"))
    if (
        meta["version"]!=version or meta["name"]!=name
        or meta["reader"]!=h.rg.sha(Path(__file__))
        or meta["panel"]!=h.rg.sha(ADMISSION)
    ):
        raise ValueError("different run")
    x=h.bundle(folder/(name+".npz"),meta["archive"])
    if (
        h.stamp(x)!=meta["arrays"] or x["sizes"].size!=meta["files"]
        or int(x["sizes"].sum())!=meta["bytes"]
    ):
        raise ValueError("estimate identity")
    return x,meta


def run(home,old,assets,out,media,metadata,name,version):
    t0=time.perf_counter()
    cpu=time.process_time()
    folder=out/"evaluated"
    receipt=folder/(name+".json")
    if receipt.exists():
        raise FileExistsError(name)
    plan=policy.approved(home,old,out,version)
    source=h.rg.sha(Path(__file__))
    raw,info=recordings.roster(metadata,media)
    n=info["admitted"]*2
    if info!=h.read(ADMISSION) or sum(plan["counts"])!=n:
        raise ValueError("changed cohort")
    if name=="base":
        model=h.read(h.REF)["gauge"]
        table=score.copies(raw,assets)
        prefix=h.read(out/"counts.json")
        d,z=feedback.possible(raw,table["draft"],h.reference(assets))
        if (
            not np.array_equal(table["signal"],z)
            or h.stamp({k:table[k] for k in ("root","draft")})!=prefix["draft"]
            or np.bincount(table["root"],minlength=4).tolist()!=plan["counts"]
            or h.stamp({k:raw[k][:,:4] for k in ("audio","video")})!=prefix["prefix"]
        ):
            raise ValueError("prefix or acquired signal")
        table["disagree"]=d
    else:
        model=h.read(home/"models.json")["models"][name]
        table=score.grade(raw,assets,h.weights(home,assets,name),model,name[-2])
    sizes=table["sizes"]
    if sizes.shape!=(n,4,4) or not (sizes>0).all():
        raise ValueError("file counts")
    digest=h.pack(folder/(name+".npz"),table)
    record=dict(
        name=name,model=model,version=version,archive=digest,panel=h.rg.sha(ADMISSION),
        arrays=h.stamp(table),reader=source,files=sizes.size,bytes=int(sizes.sum()),
        elapsed=time.perf_counter()-t0,cpu=time.process_time()-cpu,
    )
    if policy.approved(home,old,out,version)!=plan or h.rg.sha(Path(__file__))!=source:
        raise ValueError("pricing or grading changed")
    h.save(receipt,record)
    _,check=load(out,name,version)
    if record!=check:
        raise ArithmeticError("receipt readback")
    print(name,digest,sizes.size,record["bytes"],round(record["elapsed"],2),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("home","old","assets","out","media","metadata"):
        p.add_argument(key,type=Path)
    p.add_argument("name",choices=SCHEDULE)
    p.add_argument("version")
    os.umask(0o077)
    run(**vars(p.parse_args()))
