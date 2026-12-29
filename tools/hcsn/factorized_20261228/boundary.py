"""Stress the ACT vs hold boundary on valid one-tick inputs with a single permitted choice."""
import argparse
import json
from pathlib import Path

import numpy as np

from .archive import load,HERE
from .margin import deferrals
from .engine import PINS,need,digest
from .prove import choice,err
from ..internal_edit_20261228.local import Local
from ..renewal_evidence_20261228.program import encode


def examples(fees):
    lanes = np.eye(4,dtype="<f4")[np.arange(len(fees))%4,None,:]
    obs = np.zeros_like(lanes)
    return encode(obs,obs,fees[:,None,None]*lanes,lanes)


def challenge(model):
    # Identify a sign crossing numerically. The archived model alone sets the fees.
    lo,hi = np.zeros(4,"<f4"),np.ones(4,"<f4")
    for _ in range(26):
        mid = (lo+hi)*np.float32(.5)
        score = model.forward(examples(mid))[1]["ACT"][np.arange(4),0,np.arange(4)]
        lo,hi = np.where(score>0,mid,lo),np.where(score>0,hi,mid)
    bits = lo.view("<u4").astype(np.int64)
    fee = (bits[None,:]+np.arange(-6,7)[:,None]).astype("<u4").view("<f4").ravel()
    need(((fee>0)&(fee<1)).all(),"invalid crossing")
    return examples(fee)


def test(root,drives,archive,size):
    fast = load(archive,size)
    x = challenge(fast)
    with Local(root/size,drives/size,PINS[size]["manifest"]) as ref:
        _,a,_ = ref.forward(x)
    _,b,_ = fast.forward(x)
    y,z = choice(x,a),choice(x,b)
    reject = deferrals(b["ACT"],b["VERIFY"],x[...,12:16]>0)
    lane = np.arange(len(x))%4
    different = np.flatnonzero((y!=z).ravel())
    return dict(size=size, rows=len(x),inputs_sha256=digest(x), max_act_error=err(a["ACT"],b["ACT"]),
                mask_deferrals=int(reject.sum()),changes=len(different),
                changed_outside_margin=int(np.sum((~reject)&(y!=z))),
                counterexamples=[dict(i=int(i),lane=int(lane[i]),fee=float(x[i,0,8+lane[i]]),
                       dense_act=float(a["ACT"][i,0,lane[i]]), fast_act=float(b["ACT"][i,0,lane[i]]),
                       dense_action=int(y[i,0]),fast_action=int(z[i,0])) for i in different])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("models","drives","archive"):
        p.add_argument(key,type=Path)
    p.add_argument("--output",type=Path)
    a = p.parse_args()
    for size in PINS:
        data = test(a.models,a.drives,a.archive,size)
        if a.output:
            a.output.mkdir(parents=True,exist_ok=True)
            with (a.output/(size+".json")).open("x") as f:
                f.write(json.dumps(data,indent=1,allow_nan=False)+"\n")
        else:
            need(data==json.loads((HERE/"boundary"/(size+".json")).read_bytes()),"boundary differs")
        print(size,data["changes"],data["mask_deferrals"],flush=True)
