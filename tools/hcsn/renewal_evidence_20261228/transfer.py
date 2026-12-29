"""Frozen transfer replay and four sequential per-lane edits on the actual readouts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .evaluate import ROOT, controls, real_metrics, route
from .runtime import Reader, linear
from .program import encode, roles
from ..direct_stem_20261227.program import dct_basis
from .plasticity import NativeGate, Q


def check(ok, label):
    if not ok:
        raise ValueError(label)


def contexts():
    original = json.loads((ROOT/"panel.json").read_bytes())
    additional = json.loads((ROOT/"transfer_panel.json").read_bytes())["series"]
    for k in ("workflow", "run_ids"):
        vals = lambda data: {i for v in data for i in ([v[k]] if k=="workflow" else v[k])}
        check(not vals(original).intersection(vals(additional)), "overlapping panel")
    x, cost, ok = np.zeros((3,len(additional),128,4), dtype=np.float32)
    for i, sample in enumerate(additional):
        y = np.array(list(sample["y"]),dtype=float)
        check(32 <= len(y) <= 128 and all(a < b for a,b in zip(sample["timestamps"],sample["timestamps"][1:])),
              "invalid timing or length")
        x[i,:len(y),i%4] = 2*y-1
        ok[i,:,i%4] = 1
    real = encode(x, abs(x), cost, ok)
    rng = np.random.default_rng(662288)
    rates = rng.beta(1.5, 1.5, size=(12,1,4))
    truth = (rng.random((12,49,4)) < rates).astype(np.float32)
    earlier = 2*truth[:,:-1]-1
    price = rng.uniform(.05, .95, size=earlier.shape).astype(np.float32)
    permitted = rng.random(earlier.shape) > .25
    artificial = encode(earlier, abs(earlier), price, permitted)
    return additional, real, artificial, truth[:,1:]


def mixture(experts, signed):
    # Posterior conditional on events observed so far. No persistent weight fitting.
    probs = np.clip(np.stack(experts, axis=-1).astype(float), .01, .99)
    prior = np.full_like(probs[:,0],1/3)
    prediction = np.empty(signed.shape)
    for t in range(signed.shape[1]):
        observation = signed[:,t,:,None]
        if t:
            like = np.where(observation > 0, probs[:,t-1], 1-probs[:,t-1])
            updated = prior * like
            updated = updated / updated.sum(-1,keepdims=True)
            prior = np.where(observation == 0, prior, (31*updated+1/3)/32)
        prediction[:,t] = np.sum(prior*probs[:,t],axis=-1)
    return prediction


def markov(signed):
    out = np.full(signed.shape,.5)
    for b in range(len(signed)):
        for i in range(4):
            counts = np.ones((2,2))
            prev = None
            for t, x in enumerate(signed[b,:,i]):
                if x == 0:
                    continue
                y = int(x>0)
                if prev is not None:
                    counts[prev,y] += 1
                out[b,t,i] = counts[y,1]/counts[y].sum()
                prev = y
    return out


def replay(root, patches, output, size):
    samples, x, test, truth = contexts()
    history = controls(x)
    prices = np.array([.5,1.5,1.25,.75])
    charged = test[:,:,8:12]*prices
    allow = test[:,:,12:16].astype(bool)
    path = output/size
    path.mkdir(parents=True, exist_ok=False)
    gate = NativeGate()
    with Reader(root/size) as model:
        # Each real or synthetic series has its own initial state.
        hx, initial, _ = model.forward(x)
        hs, dense, _ = model.forward(test)
        history["dense"] = initial["PRED"]
        basis = dct_basis(model.cfg.width)
        with np.load(patches/size/"patch.npz",allow_pickle=False) as patch:
            check(str(patch["parent"]) == model.identity,"wrong parent")
            old, bias = model.pair("heads.PRED")
            for label, speed in [("slower",0.),("faster",1.)]:
                new = gate.mix(old, roles(basis,"PRED",fast=speed)[0],Q//2)
                check(np.array_equal(new,patch[label+"_PRED"]), "bad speed patch")
                history[label] = linear(hx,new,bias)
        history["posterior"] = mixture([history[k] for k in ("slower","dense","faster")],x[:,:,:4])
        history["transition"] = markov(x[:,:,:4])
        score = {k:real_metrics(samples, p) for k,p in history.items()}
        refs = controls(test)
        def reward(s):
            return route(s,allow,charged,truth)
        fees = {k:reward(refs[k]-charged) for k in ("compact","ema")}
        fees["original"] = reward(dense["ACT"])
        fields = {k:model.pair("heads."+k) for k in ("ACT","CTRL")}
        base = {k:w.copy() for k,(w,b) in fields.items()}
        ledger = []
        for i, rate in enumerate(prices):
            record = dict(lane=i,rate=float(rate))
            for k,(w,b) in fields.items():
                snapshot = w.copy()
                target = roles(basis, k, fee=2. if rate>1 else 0.)[0]
                step = gate.cap(Q, round((1-abs(rate-1))*Q))
                w[i] = gate.mix(w[i],target[i],step)
                keep = np.arange(4)!=i
                check(w[keep].tobytes()==snapshot[keep].tobytes(),"previous edits changed")
                check(not np.array_equal(w[i],snapshot[i]),"edit invisible")
                record[k] = sha256(w.tobytes()).hexdigest()
            check(old.tobytes()==model.pair("heads.PRED")[0].tobytes(),"forecast weight changed")
            ledger.append(record)
            fees["step"+str(i+1)] = reward(linear(hs,*fields["ACT"]))
        np.savez(path/"sequential.npz",parent=np.array(model.identity),prices=prices,
                 **{k:w for k,(w,b) in fields.items()})
        with np.load(path/"sequential.npz",allow_pickle=False) as checkpoint:
            check(str(checkpoint["parent"])==model.identity,"edit identity")
            for k,(w,b) in fields.items():
                check(checkpoint[k].tobytes()==w.tobytes(),"patch mismatch")
                w[:] = base[k]
                check(np.array_equal(linear(hs,w,b),dense[k]),"restore failure")
        report = dict(parent=model.identity, sequential=ledger, scores=score, rewards=fees,
                      calls=gate.native_calls, restored=True, workflow_overlap=0, run_overlap=0)
        np.savez_compressed(path/"replay.npz",**history, test=test, truth=truth)
        (path/"report.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
        print(size, score["dense"]["n"], {k:round(v["brier"],6) for k,v in score.items()},
              {k:round(v["average"],6) for k,v in fees.items()},flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for name in ("models","patches","output"):
        p.add_argument(name, type=Path)
    p.add_argument("sizes",nargs="+")
    a = p.parse_args()
    for s in a.sizes:
        replay(a.models,a.patches,a.output,s)
