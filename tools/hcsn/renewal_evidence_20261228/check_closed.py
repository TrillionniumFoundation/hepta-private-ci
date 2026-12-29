"""Audit chosen-feedback traces with an alternative batched transform implementation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from .spectral import forward
from .evaluate import controls
from .program import encode


def check(valid, what):
    if not valid:
        raise AssertionError(what)


def audit(root, size):
    p = root/size
    archive = p/"trial.npz"
    with np.load(archive,allow_pickle=False) as data:
        mean, outcomes, price, legal, decisions, keys = [
            data[k] for k in ("means","outcomes","fees","allow","choices","arms")]
    measures = json.loads((p/"result.json").read_bytes())["arms"]
    check(set(measures)==set(keys) and decisions.shape==(10,24,48),"arms")
    available = np.where(legal,mean-price,-1.)
    best = np.maximum(0,available.max(axis=-1))
    result = {}
    for name, chosen in zip(keys,decisions):
        check(((chosen>=0)&(chosen<=4)).all(),"action ID")
        taken = np.eye(5,dtype=bool)[chosen][:,:,1:]
        check((~taken|legal).all(),"illegal action")
        gain = np.where(taken,outcomes-price,0.).sum(axis=-1)
        regret = best-np.where(taken,mean-price,0.).sum(axis=-1)
        stats = measures[name]
        check(np.max(abs(regret.mean(axis=1)-stats["per_world"])) < 1e-12,"world metric")
        check(abs(regret.mean()-stats["regret"])<1e-12 and
              abs(gain.mean()-stats["realized"])<1e-12,"aggregate")
        history = np.zeros_like(mean)
        history[:,1:] = np.where(taken[:,:-1],2*outcomes[:,:-1]-1,0)
        events = encode(history,abs(history),price,legal)
        key = name.split("_")[0]
        if key in ("dense","reset"):
            # Replay the closed-loop inputs as a causal open-loop scan, without
            # the resident engine's batched interleaving of reset and live rows.
            scores = np.concatenate([forward(size,part,reset=key=="reset")["ACT"]
                                     for part in np.split(events,6)]).astype(float)
        else:
            scores = controls(events)[key].astype(float)-price
        if name.endswith("_bonus"):
            scores += .4/np.sqrt(1+abs(history).cumsum(axis=1))
        all_scores = np.concatenate([np.zeros_like(scores[:,:,:1]),np.where(legal,scores,-np.inf)],axis=-1)
        alternative = all_scores.argmax(axis=-1)
        margin = all_scores.max(axis=-1)-np.take_along_axis(all_scores,chosen[...,None],axis=-1)[...,0]
        # Different numerical profiles may resolve near ties differently.
        check(float(margin.max()) < 2e-5,"unexplained action")
        result[str(name)] = dict(action_differences=int(np.sum(chosen!=alternative)),
                                 max_shortfall=float(margin.max()), decisions=int(chosen.size))
    diffs = {}
    for method in ("reset","compact","ema","beta"):
        a=np.array(measures["dense"]["per_world"])
        b=np.array(measures[method]["per_world"])
        diffs[method]=dict(win=int(sum(a<b)),tie=int(sum(a==b)),loss=int(sum(a>b)),
                           changed_actions=int(np.count_nonzero(decisions[0]!=decisions[list(keys).index(method)])))
    return dict(size=size, verified=True, comparison=diffs, actions=result,
                archive_sha256=sha256(archive.read_bytes()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("sizes",nargs="+")
    args=parser.parse_args()
    for size in args.sizes:
        print(json.dumps(audit(args.root,size),allow_nan=False),flush=True)
