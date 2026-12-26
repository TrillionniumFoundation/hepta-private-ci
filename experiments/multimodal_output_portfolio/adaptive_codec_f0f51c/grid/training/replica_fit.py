"""Repeat the nine common starts. Use the original two training loops."""

import argparse
from pathlib import Path
import numpy as np

import replica_inputs as r

it,w,pb = r.it,r.w,r.pb


def fingerprint(folder):
    return {
        "fit":w.rg.sha(Path(__file__)), "origin":r.pins(),
        "inputs":w.rg.sha(folder/"inputs.json"),
    }


def frame_digest(frame):
    return pb.summary({k:getattr(frame,k).numpy() for k in ("read","code","center")})


def teaching(folder, d, name):
    root = folder/"warm"/name
    record = r.read(root/"record.json")
    weights = root/"model.npz"
    spec = r.read(folder/"inputs.json")
    if (
        record["panel"]!={"manifest":w.rg.sha(folder/"inputs.json")}
        or record["code"]!=w.check() or record["file"]!=w.rg.sha(weights)
        or any(record[k]!=spec["initial"][name][k] for k in ("initial","shared","tape"))
    ):
        raise ValueError("warm record")
    m = w.load(weights,name[-1])
    if w.stamp(m)!=record["trained"]:
        raise ValueError("warm tensors")
    frame, checks = r.paired.basis.estimate(m,d)
    return m, frame, checks, record


def make_start(cache, assets, seed, kind):
    folder,d,b,z = r.recover(cache)
    source = fingerprint(folder)
    name = str(seed)+kind
    original = r.read(pb.PAIRS)[kind]["pair"][name]["start"]
    old = pb.frozen.heads()["models"][name]
    r.warm_start(folder,d,assets,seed,kind)
    m,frame,checks,parent = teaching(folder,d,name)
    out = folder/"aligned"/name
    if (out/"record.json").exists():
        load(folder,d,name)
        return
    out.mkdir(parents=True,mode=0o700)
    seq = r.paired.sequence(seed,len(d["x"]))
    if r.tape(seq)!=original["tape"]:
        raise ValueError("training samples")
    train = r.paired.study(d,m,frame,seq,"start")
    m.eval()
    state = w.save(m,out/"model.npz")
    grades = pb.frozen.evaluate(m,d)
    scores = pb.frozen.metrics(d["labels"].numpy(),grades)
    direct = it.check_views.compare(m,frame,d,b,z)
    check = it.check_views.probe(m,frame,d,b,z,{"results":scores})
    start = it.summary(it.v.appraise(m,frame,d,b,z))
    if start["J"]!=check["soft_J"] or start["loss"]!=check["full_training_sup"]:
        raise ArithmeticError("objective mismatch")
    compare = {
        "warm_tensors":parent["trained"]==old["trained"],
        "warm_archive":parent["file"]==old["file"],
        "same_start_tensors":w.stamp(m)==original["trained"],
        "same_start_archive":state==original["weights"],
        "same_basis_stats":checks==original["basis"],
        "max_mean_change":float(abs(np.asarray(scores["means"])-original["results"]["means"]).max()),
    }
    rec = dict(
        source=source,name=name,parent=parent["trained"],frame=frame_digest(frame),
        basis=checks,trained=w.stamp(m),weights=state,results=scores,
        training=train,tape=r.tape(seq),verification=direct,probe=check,
        comparison=compare,start=start,
    )
    if fingerprint(folder)!=source:
        raise ValueError("fit changed")
    r.write(out/"record.json",rec)
    load(folder,d,name)
    print("ready",name,compare,start["J"],start["loss"],flush=True)


def load(folder,d,name):
    dest = folder/"aligned"/name
    info = r.read(dest/"record.json")
    net,frame,checks,parent = teaching(folder,d,name)
    if (
        info["name"]!=name or info["source"]!=fingerprint(folder)
        or checks!=info["basis"] or info["frame"]!=frame_digest(frame)
        or info["parent"]!=w.stamp(net) or parent["trained"]!=info["parent"]
        or w.rg.sha(dest/"model.npz")!=info["weights"]
    ):
        raise ValueError("paired start")
    aligned = w.load(dest/"model.npz", name[-1])
    if w.stamp(aligned)!=info["trained"]:
        raise ValueError("aligned state")
    return aligned,frame,info


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache",type=Path)
    p.add_argument("assets",type=Path)
    p.add_argument("seed",type=int,choices=w.SEEDS)
    p.add_argument("kind",choices=w.KINDS)
    r.mode()
    make_start(**vars(p.parse_args()))
