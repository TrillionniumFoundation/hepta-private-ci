"""Train three matched logit corrections from the same supervised endpoint."""

import argparse
import os
from pathlib import Path
import time

import numpy as np
import scipy

import exposures
import holdout as h
import marginal as m
import receiver


KINDS=("S","T","W")
RIDGE={"1":1.,"2":.1,"3":.01}
KEYS=("text.weight","text.bias")


def inputs(home,old,out,name):
    training,dev=[exposures.load(home,old,out,name,t) for t in ("train","dev")]
    refs={t:h.rg.sha(out/"states"/(name+"_"+t+".json")) for t in ("train","dev")}
    if set(training[0]["actor"])&set(dev[0]["actor"]):
        raise ValueError("overlap")
    return training[0],dev[0],refs


def model_path(home,assets,out,slot,label):
    if label=="B":
        return h.weights(home,assets,slot)
    if label not in [kind+j for kind in KINDS for j in RIDGE]:
        raise ValueError("unknown candidate")
    return out/"candidates"/slot/(label+".npz")


def code():
    return {Path(p).name:h.rg.sha(Path(p)) for p in (__file__,m.__file__,exposures.__file__)}


def differences(parent,trial):
    if set(parent)!=set(trial) or any(
        trial[k].shape!=x.shape or trial[k].dtype!=x.dtype or not np.isfinite(trial[k]).all()
        for k,x in parent.items()
    ):
        raise ValueError("tensor schema")
    changes={}
    for k,t in trial.items():
        prev=parent[k]
        if prev.tobytes()!=t.tobytes():
            if k not in KEYS:
                raise ValueError("cross-component edit")
            changes[k]=int((t.view(np.uint64)!=prev.view(np.uint64)).sum())
    return changes


def locked(home,old,out,slot):
    row=h.read(out/"candidates"/slot/"fit.json")
    if (
        row["code"]!=code() or row["binding"]!=exposures.version(home,old,slot)
        or any(h.rg.sha(out/"states"/(slot+"_"+s+".json"))!=row["data"][s]
               for s in ("train","dev"))
    ):
        raise ValueError("fit identity")
    return row


def run(home,old,assets,out,slot):
    base=out/"candidates"/slot
    if (base/"fit.json").exists():
        raise FileExistsError("complete fit")
    begin=time.perf_counter()
    cpu=time.process_time()
    binding=exposures.version(home,old,slot)
    fit,dev,refs=inputs(home,old,out,slot)
    parent=receiver.load(model_path(home,assets,out,slot,"B"),binding["parent"])
    cols=sum(parent[k].size for k in KEYS)
    if cols!=520 or any(
        not np.array_equal(m.answer(d,parent),d["logits"].argmax(1)) for d in (fit,dev)
    ):
        raise ArithmeticError("parent replay")
    variants={"B":dict(
        model=binding["parent"],fit=m.measure(fit,parent,parent),
        dev=m.measure(dev,parent,parent),eligible=True,changes={},
    )}
    for kind in KINDS:
        for j,penalty in RIDGE.items():
            start=time.process_time()
            label=kind+j
            try:
                candidate,info=m.fit(fit,parent,kind,penalty)
            except ArithmeticError as err:
                variants[label]=dict(eligible=False,reason=str(err),cpu=time.process_time()-start)
                continue
            elapsed=time.process_time()-start
            changes=differences(parent,candidate)
            path=model_path(home,assets,out,slot,label)
            image=h.pack(path,candidate)
            model=receiver.load(path,image)
            if changes!=differences(parent,model):
                raise ArithmeticError("checkpoint")
            variants[label]=dict(
                kind=kind,penalty=penalty,model=image,changes=changes,problems=info,
                eligible=all(x["eligible"] for x in info),cpu=elapsed,
                fit=m.measure(fit,parent,model),dev=m.measure(dev,parent,model),
            )
    receipt=dict(
        binding=binding,data=refs,code=code(),variants=variants,
        cpu=time.process_time()-cpu,elapsed=time.perf_counter()-begin,scope=cols,
        scipy=scipy.__version__,fixed_arrays=h.stamp({k:v for k,v in parent.items() if k not in KEYS}),
    )
    digest=h.save(base/"fit.json",receipt)
    if locked(home,old,out,slot)!=receipt:
        raise ValueError("fit readback")
    print(digest,slot,sum(v["eligible"] for v in variants.values()),round(receipt["cpu"],3))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("home","old","assets","out"):
        p.add_argument(field,type=Path)
    p.add_argument("slot",choices=exposures.SLOTS)
    os.umask(0o077)
    run(**vars(p.parse_args()))
