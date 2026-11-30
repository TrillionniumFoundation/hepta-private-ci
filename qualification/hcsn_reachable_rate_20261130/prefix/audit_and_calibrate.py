"""Reload physical and linear candidates, audit scores, fit one validation temperature."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
import torch
import train as t


def nll(a,y):
    return float(np.mean(logsumexp(a,axis=1)-a[np.arange(len(y)),y]))


def main():
    base=t.args.out
    records=json.loads((base/"RESULTS.json").read_text())
    x,labels,test,truth,_=t.study.read_inputs(t.args.data)
    x,test=x[:,:t.STEPS].contiguous(),test[:,:t.STEPS].contiguous()
    audited={}
    for seed,row in records["seeds"].items():
        path=base/str(seed)
        with np.load(path/"split.npz") as d: val=d["validation"]; ids=d["ids"]
        assert len(set(ids)&set(val))==0 and len(np.unique(ids))==320 and len(np.unique(val))==160
        assert np.array_equal(np.bincount(labels[ids]),np.full(10,32))
        records_seed={}
        for arm,a in row["arms"].items():
            model=t.Physical()
            if arm in ("raw","linear"):
                model=t.linear(x[ids],labels[ids].numpy(),int(seed),arm=="linear")[0]
            file=path/(arm+".pt")
            if t.checksum(file)!=a["state_sha256"]:raise ValueError("bad state")
            model.load_state_dict(torch.load(file,weights_only=True))
            model.eval()
            control,validation=t.evaluate(model,x[val],labels[val])
            held,scores=t.evaluate(model,test,truth)
            with np.load(path/(arm+".npz")) as raw:
                delta=float(np.max(np.abs(raw["logits"]-scores)))
                assert np.array_equal(truth.numpy(),raw["targets"])
            assert delta<1e-6 and abs(held["nll"]-a["held"]["nll"])<1e-10
            assert abs(control["nll"]-a["validation"]["nll"])<1e-10
            fit=minimize_scalar(lambda lt:nll(validation*np.exp(-lt),labels[val].numpy()),method="bounded",
                                bounds=(-4,4),options={"xatol":1e-10})
            temp=float(np.exp(fit.x))
            records_seed[arm]=dict(max_held_logit_replay_error=delta,temperature=temp,
                                   held_calibrated_nll=nll(scores/temp,truth.numpy()),
                                   validation_calibrated_nll=float(fit.fun),
                                   computed_supervised_examples=a["supervised_uses"]+(16 if arm=="wall_bp" else 0))
        audited[seed]=records_seed
    (base/"AUDIT.json").write_text(json.dumps(audited,indent=2)+"\n")


if __name__=="__main__":main()
