"""Exact proposal/acceptance loop from iterate, bound to the new nine starts."""

import argparse
from pathlib import Path
import time
import torch
import numpy as np

import replica_fit as fit

r = fit.r
it,w = r.it,r.w


def identify(folder, name):
    return dict(
        update=w.rg.sha(Path(__file__)), fit=fit.fingerprint(folder),
        record=w.rg.sha(folder/"aligned"/name/"record.json"),
    )


def training(folder, signature, check_signature, name, net, frame, bank, expected,
             *, steps=it.STEPS, through=None):
    started = time.perf_counter()
    clock = time.process_time()
    if name[-2:] not in it.PAIRS:
        raise ValueError("arm")
    coeff = 128 if name[-1]=="P" else 0
    d,b,z = bank
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if (folder/"record.json").exists():
        raise FileExistsError("done")
    parent = w.stamp(net)
    mu = torch.zeros_like(it.vector(net))
    nu = torch.zeros_like(mu)
    rec = it.restore(folder,net,mu,nu,signature,parent)
    p = it.v.appraise(net,frame,d,b,z)
    stats = it.summary(p)
    if rec is None:
        if stats!=expected:
            raise ArithmeticError("start score")
        rec=dict(name=name,source=signature,parent=parent,coefficient=coeff,
                 initial=stats,trajectory=[],eta=3e-4,wall=0.0,cpu=0.0)
    elif (
        rec["current"]!=stats or rec["initial"]!=expected
        or rec["coefficient"]!=coeff or len(rec["trajectory"])>steps
        or rec["optimizer"]!={"mu":r.pb.stamp(mu.numpy()),"nu":r.pb.stamp(nu.numpy())}
    ):
        raise ValueError("restart score or moments")
    start=len(rec["trajectory"])
    w0,c0 = rec["wall"],rec["cpu"]
    print("start",name,start,stats["J"],stats["loss"],flush=True)
    for step in range(start+1,steps+1):
        p,stats,row,rate = it.move(
            net,frame,d,(b,z),p,stats,coeff,rec["eta"],mu,nu,step
        )
        rec["trajectory"].append(row)
        rec.update(
            eta=rate,current=stats,at=w.stamp(net),
            wall=w0+time.perf_counter()-started,cpu=c0+time.process_time()-clock
        )
        print(name,step,row["kept"],stats["J"],stats["loss"],stats["argmax_J"],
              rate,round(rec["cpu"],2),flush=True)
        if step%8==0:
            if signature!=check_signature():
                raise ValueError("changed code")
            rec["optimizer"]={"mu":r.pb.stamp(mu.numpy()),"nu":r.pb.stamp(nu.numpy())}
            it.checkpoint(folder,step,net,mu,nu,rec)
            if through==step:
                return None
    weights = folder/"model.npz"
    if weights.exists():
        if w.stamp(w.load(weights,name[-2]))!=rec["at"]:
            raise ValueError("model conflict")
        rec["weights"]=w.rg.sha(weights)
    else:
        rec["weights"]=w.save(net,weights)
    loaded = w.load(weights,name[-2])
    if (
        w.stamp(loaded)!=rec["at"]
        or it.summary(it.v.appraise(loaded,frame,d,b,z))!=stats
        or signature!=check_signature()
    ):
        raise ArithmeticError("weights, score or source")
    r.write(folder/"record.json",rec)
    print("finished",name,rec["weights"],flush=True)
    return rec


def run(cache,seed,arm):
    folder,d,b,z=r.recover(cache)
    tag = str(seed)+arm[0]
    name = str(seed)+arm
    def signature():
        return identify(folder,tag)
    source = signature()
    net,frame,info=fit.load(folder,d,tag)
    if info["trained"]!=w.stamp(net):
        raise ValueError("parent")
    return training(folder/"updates"/name,source,signature,name,net,
                    frame,(d,b,z),info["start"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cache",type=Path)
    p.add_argument("seed",type=int,choices=w.SEEDS)
    p.add_argument("arm",choices=it.PAIRS)
    r.mode()
    run(**vars(p.parse_args()))
