"""Reconstruct six repository residual operator fixtures, with no actions."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys

import numpy as np
from threadpoolctl import threadpool_limits
from .verify import require

REV = "3538ca3c7a2e6544c618456e1bb91143a8cc0782"
PREFIX = "codex-rs/hepta-neuron/tests/fixtures/residual-memory"


def read(repo,seed,task):
    ref = f"{REV}:{PREFIX}/seed-{seed}-{task}.json"
    data = sp.check_output(["git","--no-lazy-fetch","-C",repo,"show",ref])
    return json.loads(data)


def tensors(case,task):
    raw = case["artifact_json"].encode()
    require(sha256(raw).hexdigest()==case["artifact_sha256"],"artifact")
    model = json.loads(raw)
    require(model["encoder_sha256"]==case["encoder_sha256"],"encoder")
    require(model["output_profile"]=="inventory_"+task,"profile")
    d,r = model["dimension"],model["rank"]
    n = {"semantic":12,"skill":28}[task]
    stream = sha256()
    arrays = []
    for key,shape in (("A",[r,d]),("B",[d,r]),("head.bias",[n]),("head.weight",[n,d])):
        tensor = model["tensors"][key]
        require(tensor["shape"]==shape,"shape")
        data = bytes.fromhex(tensor["f32le_hex"])
        stream.update(json.dumps([key,shape,"float32"],separators=(",",":")).encode())
        stream.update(data)
        arr = np.frombuffer(data,dtype="<f4").reshape(shape)
        require(np.isfinite(arr).all(),"nonfinite tensor")
        arrays.append(arr)
    require(stream.hexdigest()==case["parameter_sha256"]==model["parameter_sha256"],"parameters")
    return arrays


def decode(scores,task):
    if task=="semantic":
        prob = np.float32(1)/(1+np.exp(-scores))
        x,y,z = ((prob>=np.float32(.5)).reshape(3,4)@np.array([1,2,4,8])).tolist()
        return dict(kind="semantic",reserve=x,pack=y,limit=z)
    a = scores.reshape(4,7)
    b = np.exp(a-a.max(axis=1,keepdims=True))
    p = b/np.cumsum(b,axis=1)[:,[-1]]
    return dict(kind="skill",program=p.argmax(axis=1).tolist())


def evaluate(case,task):
    a,b,bias,w = tensors(case,task)
    def dot(m,x):
        # Fixed left-to-right float32 reduction rather than a vendor GEMV.
        return np.cumsum(m*x,axis=1,dtype=np.float32)[:,-1]
    fn = w+(w@b)@a
    max_err = np.zeros(3)
    mismatch = [0,0,0]
    close = [0,0,0]
    exact = [0,0,0]
    for row in case["cases"]:
        x = np.asarray(row["features"],np.float32)
        ref = np.asarray(row["logits"],np.float32)
        require(np.isfinite(x).all() and np.isfinite(ref).all(),"finite")
        for j,score in enumerate((dot(w,x+dot(b,dot(a,x)))+bias,
                                  w@(x+b@(a@x))+bias,fn@x+bias)):
            require(score.dtype==np.float32 and np.isfinite(score).all(),"precision")
            err = abs(score-ref)
            max_err[j] = max(max_err[j],float(err.max()))
            close[j] += int((err<=1e-4+1e-5*abs(ref)).sum())
            exact[j] += int((score==ref).sum())
            mismatch[j] += int(decode(score,task)!=row["value"])
    cases = len(case["cases"])
    require(mismatch[0]==0 and close[0]==len(w)*cases,"reference contract")
    return dict(seed=case["seed"],task=task,rank=len(a),dim=len(a[0]),cases=cases,
                params=sum(t.size for t in (a,b,w,bias)),outputs=len(w)*cases,
                max_abs_error=max_err.tolist(),value_mismatch=mismatch,close=close,identical=exact)


def run(repo):
    return dict(revision=REV,methods=["ordered","factored_blas","folded_blas"],
                rows=[evaluate(read(repo,i,m),m) for i in (731,732,733) for m in ("semantic","skill")],
                native_rust_executed=False,model_changed=False,authority=False)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
