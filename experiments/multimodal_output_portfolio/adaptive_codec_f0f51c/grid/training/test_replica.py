"""Fresh-process recovery for the full optimizer path using training speaker 3."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

import replica_inputs as r

it,w = r.it,r.w


def step(cache, assets, kind, stage):
    folder,d,b,z = r.recover(cache,small=True)
    g,_ = r.reference(assets)
    m = r.constructor(g,{})(kind,17)
    frame,_ = r.paired.basis.estimate(m,d)
    initial = w.stamp(m)
    dest = folder/("test_"+kind)
    spec = dict(source=r.pins(),test=w.rg.sha(Path(__file__)))
    mu = torch.zeros_like(it.vector(m))
    nu = torch.zeros_like(mu)
    if stage=="prepare":
        dest.mkdir(mode=0o700)
        states = []
        for fast in (False,True):
            p = it.v.appraise(m,frame,d,b,z,16,fast)
            vec = it.v.accumulate(m,frame,d,p,128,16,fast)
            states.append((p,vec))
        error = {
            "derivative":float(abs(states[1][1]-states[0][1]).max()),
            "J":abs(states[0][0].book.price-states[1][0].book.price),
            "quality":float(abs(states[0][0].quality-states[1][0].quality).max()),
        }
        if max(error.values())>1e-10:
            raise ArithmeticError("reduction")
        rec = dict(
            parent=initial,source=spec,name=dest.name,eta=0.0003,
            errors=error,trajectory=[],
        )
    else:
        rec = it.restore(dest,m,mu,nu,spec,initial)
        if rec is None or len(rec["trajectory"])!=1:
            raise ArithmeticError("restart")
    # Compute step 2 both without interruption and after a new process opens state_01.
    p = it.v.appraise(m,frame,d,b,z)
    a = it.summary(p)
    if stage=="resume" and rec["current"]!=a:
        raise ArithmeticError("different evaluation")
    for t in range(1+len(rec["trajectory"]),3):
        p,a,row,h = it.move(m,frame,d,(b,z),p,a,128,rec["eta"],mu,nu,t)
        rec["trajectory"].append(row)
        rec.update(current=a,at=w.stamp(m),eta=h)
        if t==1:
            it.checkpoint(dest,t,m,mu,nu,rec)
    result = dict(
        checksum=r.hashlib.sha256(w.dump(rec).encode()).hexdigest(),
        at=rec["at"],mu=r.pb.stamp(mu.numpy()),nu=r.pb.stamp(nu.numpy()),
        errors=rec["errors"],choices=[row["kept"] for row in rec["trajectory"]],
    )
    if stage=="prepare":
        r.write(dest/"control.json",result)
    elif result!=r.read(dest/"control.json"):
        raise ArithmeticError("optimizer mismatch")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cache",type=Path)
    p.add_argument("assets",type=Path)
    p.add_argument("stage",choices=("prepare","resume"))
    a=p.parse_args()
    r.mode()
    print(json.dumps({k:step(a.cache,a.assets,k,a.stage) for k in w.KINDS}))
