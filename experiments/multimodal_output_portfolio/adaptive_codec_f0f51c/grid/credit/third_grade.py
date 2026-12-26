"""Post-lock grading on a disjoint recording panel with all four file types."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import feedback
import holdout as h
import credit_lock as policy
import exposures
import third
import score

ADMISSION=Path(__file__).resolve().with_name("admission_v1.json")
NAMES={name+"_"+kind:(name,kind) for name in exposures.SLOTS for kind in policy.MODES}
SCHEDULE=("base",*NAMES)


def file_input(home,assets,out,plan,name):
    slot,kind=NAMES[name]
    record=plan["models"][slot][kind]
    model=record["model"]
    return policy.verify_model(home,assets,out,slot,record["alias"],model),model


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


def run(home,old,assets,out,name,media,metadata,prior,version):
    t0=time.perf_counter()
    cpu=time.process_time()
    folder=out/"evaluated"
    receipt=folder/(name+".json")
    if receipt.exists():
        raise FileExistsError(name)
    plan=policy.locked(home,old,out,version)
    source=h.rg.sha(Path(__file__))
    raw,info=third.roster(metadata,media,prior)
    n=info["admitted"]*2
    if info!=h.read(ADMISSION) or sum(plan["counts"])!=n:
        raise ValueError("changed cohort")
    if name=="base":
        model=h.read(h.REF)["gauge"]
        table=score.copies(raw,assets)
        prefix=h.read(out/"prefix.json")
        d,z=feedback.possible(raw,table["draft"],h.reference(assets))
        if (
            not np.array_equal(table["signal"],z)
            or h.stamp({k:table[k] for k in ("root","draft")})!=prefix["signals"]
            or np.bincount(table["root"],minlength=4).tolist()!=plan["counts"]
            or h.stamp({k:raw[k][:,:4] for k in ("audio","video")})!=prefix["media"]
        ):
            raise ValueError("prefix or acquired signal")
        table["disagree"]=d
    else:
        path,model=file_input(home,assets,out,plan,name)
        table=score.grade(raw,assets,path,model,"H")
        ids=np.arange(n)
        truth=raw["labels"][ids//2,ids%2]
        if not np.array_equal(table["quality"][:,:,0],table["words"]==truth[:,None]):
            raise ArithmeticError("word recovery")
    sizes=table["sizes"]
    if sizes.shape!=(n,4,4) or not (sizes>0).all():
        raise ValueError("file counts")
    digest=h.pack(folder/(name+".npz"),table)
    record=dict(
        name=name,model=model,version=version,archive=digest,panel=h.rg.sha(ADMISSION),
        arrays=h.stamp(table),reader=source,files=sizes.size,bytes=int(sizes.sum()),
        elapsed=time.perf_counter()-t0,cpu=time.process_time()-cpu,
    )
    if policy.locked(home,old,out,version)!=plan or h.rg.sha(Path(__file__))!=source:
        raise ValueError("pricing or grading changed")
    h.save(receipt,record)
    _,check=load(out,name,version)
    if record!=check:
        raise ArithmeticError("receipt readback")
    print(name,digest,sizes.size,record["bytes"],round(record["elapsed"],2),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("home","old","assets","out"):
        p.add_argument(key,type=Path)
    p.add_argument("name",choices=SCHEDULE)
    for key in ("media","metadata","prior"):
        p.add_argument(key,type=Path)
    p.add_argument("version")
    os.umask(0o077)
    run(**vars(p.parse_args()))
