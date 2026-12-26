"""Bind complete checkpoints, recomputed endpoints, the 12 matched arms and the 3 retained HP files."""

import argparse
from pathlib import Path

import numpy as np

import replica_update as u
import review_update as review

r,w,it = u.r,u.w,u.it
ROOT = Path(__file__).resolve().parent
PRESERVED = ROOT/"preserved_v1.json"


def provenance():
    return {path.name:w.rg.sha(path) for path in (
        Path(__file__),Path(review.__file__),Path(u.__file__),PRESERVED
    )}


def check(cache, assets, seed, arm):
    folder,d,b,z = r.recover(cache)
    source = provenance()
    name = str(seed)+arm
    tag = name[:-1]
    where = folder/"updates"/name
    receipt = where/"record.json"
    ledger = review.files(where,len(b),it.STEPS)
    rec = r.read(receipt)
    if rec["source"]!=u.identify(folder,tag):
        raise ValueError("trainer changed")
    m,frame,info = u.fit.load(folder,d,tag)
    if rec["parent"]!=w.stamp(m) or info["start"]!=rec["initial"]:
        raise ArithmeticError("paired start")
    final = w.load(where/"model.npz",arm[0])
    joined = it.v.appraise(final,frame,d,b,z)
    if w.stamp(final)!=rec["at"] or it.summary(joined)!=rec["current"]:
        raise ArithmeticError("final objective")
    test=it.check_views.compare(final,frame,d,b,z)
    ref=it.v.appraise(final,frame,d,b,z,size=64,fast=False)
    qdiff=float(abs(joined.quality-ref.quality).max())
    harddiff=float(abs(joined.hard-ref.hard).max())
    if max(qdiff,harddiff,abs(ref.loss-joined.loss),
           abs(ref.book.price-joined.book.price),abs(ref.hard_price-joined.hard_price))>1e-10:
        raise ArithmeticError("full forward")
    # Independently rebuild a final parameter vector from the serialized state.
    with np.load(where/"state_32.npz",allow_pickle=False) as archive:
        if not np.array_equal(it.vector(final).numpy(),archive["weight"]):
            raise ArithmeticError("last checkpoint")
    result = dict(
        training=ledger,source=source,name=name,kind=arm[0],parent=rec["parent"],
        sha256=rec["weights"],state=rec["at"],training_record=w.rg.sha(receipt),
        checks=dict(max_parameter_delta=test["errors"]["parameters"],
                    max_quality=qdiff,max_hard=harddiff,
                    J_direct=ref.book.price,J_argmax_direct=ref.hard_price),
        cpu_seconds=rec["cpu"],wall_seconds=rec["wall"],
    )
    if arm=="HP":
        trial=r.read(PRESERVED)["trial"][name]
        prior=assets/(name+"-market1.npz")
        if w.rg.sha(prior)!=trial["weights_sha256"]:
            raise ArithmeticError("old HP identity")
        base=w.load(prior,"H")
        old=it.v.appraise(base,frame,d,b,z)
        result["original"] = {
            "sha256":trial["weights_sha256"],"state":w.stamp(base),
            "same_parameters":w.stamp(base)==rec["at"],
            "max_parameter_change":float((it.vector(final)-it.vector(base)).abs().max()),
            "mean_quality_change":(joined.hard-old.hard).mean((0,1)).tolist(),
            "word_accuracy_flips":int((joined.hard[:,:,0]!=old.hard[:,:,0]).sum()),
            "J":old.book.price,"J_argmax":old.hard_price,
            "old_record":[trial["after"][1],trial["after"][2]],
        }
    if provenance()!=source:
        raise ValueError("checker changed")
    r.write(where/"check.json",result)
    print(name,ledger["after"],result["sha256"],flush=True)


def gather(cache,assets):
    folder=cache/"complete"
    seed_set=[]
    arms={}
    found={}
    models={}
    source=provenance()
    for seed in w.SEEDS:
        for kind in w.KINDS:
            tag=str(seed)+kind
            warm=r.read(folder/"warm"/tag/"record.json")
            align=r.read(folder/"aligned"/tag/"record.json")
            if (
                align["source"]!=u.fit.fingerprint(folder) or
                align["parent"]!=warm["trained"] or align["trained"] in found
            ):
                raise ValueError("starts")
            found[align["trained"]]=tag
            seed_set.append(dict(
                name=tag,shared=warm["shared"],warm_tape=warm["tape"],tape=align["tape"],
                warm=warm["trained"],start=align["trained"],match=align["comparison"],
                warm_cpu=warm["cpu"],align_cpu=align["training"]["cpu"],
                start_error=align["verification"]["errors"]["parameters"],
            ))
        for field in ("tape","warm_tape","shared"):
            if len({obj[field] for obj in seed_set[-3:]})!=1:
                raise ArithmeticError("unpaired")
        for arm in it.PAIRS:
            name=str(seed)+arm
            loc=folder/"updates"/name
            obj=r.read(loc/"check.json")
            rec=r.read(loc/"record.json")
            if (
                obj["source"]!=source or found[obj["parent"]]!=name[:-1]
                or obj["name"]!=name or obj["kind"]!=arm[0]
                or obj["training_record"]!=w.rg.sha(loc/"record.json")
                or obj["sha256"]!=w.rg.sha(loc/"model.npz")
                or obj["training"]!=review.files(loc,4352,32)
                or rec["source"]!=u.identify(folder,name[:-1])
            ):
                raise ValueError("receipt")
            arms[name]={k:v for k,v in obj.items() if k!="source"}
            models[name]=obj["sha256"]
            if arm=="HP":
                old=obj["original"]["sha256"]
                if w.rg.sha(assets/(name+"-market1.npz"))!=old:
                    raise ValueError("old file")
                models[str(seed)+"HO"]=old
        if arms[str(seed)+"HP"]["parent"]!=arms[str(seed)+"HS"]["parent"]:
            raise ValueError("start")
    if len(models)!=15 or len(arms)!=12 or len(found)!=9:
        raise ValueError("coverage")
    data=r.read(folder/"inputs.json")
    summary=dict(arms=arms,starts=seed_set,provenance=source,
                 inputs=w.rg.sha(folder/"inputs.json"),file=data["file"],
                 bank_equal=data["equal_to_original"])
    r.write(folder/"checked.json",summary)
    pub=dict(
        protocol="GRID paired replica 1, HO is the preserved HP sensitivity only",
        ledger=w.rg.sha(folder/"checked.json"),models=models,
        reference=r.read(r.STATIC),cut=w.rg.sha(r.pb.LOCK)
    )
    r.write(folder/"models.json",pub)
    print(w.dump(pub),end="")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cache",type=Path)
    p.add_argument("assets",type=Path)
    p.add_argument("seed",type=int,choices=(0,*w.SEEDS))
    p.add_argument("arm",choices=it.PAIRS,nargs="?")
    a=p.parse_args()
    r.mode()
    if not a.seed and a.arm is None:
        gather(a.cache,a.assets)
    elif a.seed and a.arm:
        check(a.cache,a.assets,a.seed,a.arm)
    else:
        raise ValueError("mode")
