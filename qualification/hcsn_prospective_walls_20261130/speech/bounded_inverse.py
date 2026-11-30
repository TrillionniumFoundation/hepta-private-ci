"""Recover hidden projected speech input from a quantized terminal boundary history.

Frozen encoder. Three causal estimators. Calibration uses the original 1152
training exposures, with fixed hyperparameters and all 2200 archived test clips.
"""
import json
from pathlib import Path

import numpy as np
import torch
from stream import EXPECTED
from study import make_model, read_inputs, sha


DTYPES=(torch.float64, torch.float32, torch.float16, torch.bfloat16)


def observe(model, frames):
    states = [c.initial_state(len(frames)) for c in model.cells]
    marks, drives = [], []
    for frame in frames.unbind(1):
        wire=frame
        inputs=[]
        for i, c in enumerate(model.cells):
            old=states[i]
            inputs.append(c.input_projection(wire)+c.recurrent(old.log_boundary)+c.flow_feedback*old.refractory)
            states[i]=c.step(wire,old)
            wire=states[i].log_boundary
        marks.append(wire)
        drives.append(torch.stack(inputs,1))
    return torch.stack(marks,1), torch.stack(drives,1)


def collection(model,frames):
    observations=[observe(model,x) for x in frames.split(48)]
    return tuple(torch.cat(field) for field in zip(*observations))


def bounded_inverse(model, observations, limit, inverse):
    states = [c.initial_state(len(observations)) for c in model.cells]
    estimates=[]
    for wire in observations.unbind(1):
        recovered=[]
        for i in reversed(range(len(model.cells))):
            c,old=model.cells[i],states[i]
            # Nearest feasible real mark for the train-calibrated drive box.
            bound=torch.tanh(limit[i])
            signal=torch.clamp(torch.expm1(wire)/c.log_wall_gain,-bound,bound)
            projection=(torch.atanh(signal)-c.recurrent(old.log_boundary)
                        -c.flow_feedback*old.refractory-c.input_projection.bias)
            wire=projection @ inverse[i]
            recovered.append(wire)
        estimates.append(projection)
        for i, c in enumerate(model.cells):
            states[i]=c.step(recovered[-1-i],states[i])
    return torch.stack(estimates,1)


def causal_ridge(train_marks,train_projection,held_marks):
    estimates=[]
    for t in range(train_marks.shape[1]):
        x=train_marks[:,:t+1].flatten(1)
        test=held_marks[:,:t+1].flatten(1)
        mean=x.mean(0)
        scale=x.std(0,correction=0).clamp_min(1e-8)
        x=(x-mean)/scale
        test=(test-mean)/scale
        y=train_projection[:,t]
        bias=y.mean(0)
        gram=x.T @ x/len(x)+1e-4*torch.eye(x.shape[1],dtype=x.dtype)
        weight=torch.linalg.solve(gram,x.T @ (y-bias)/len(x))
        estimates.append(test @ weight+bias)
    return torch.stack(estimates,1)


def metrics(pred, actual):
    difference=pred-actual
    assert torch.isfinite(difference).all()
    tail=difference.abs().flatten(1).amax(1)
    return {"rmse":difference.square().mean().sqrt().item(),
            "per_utterance_max_abs_p50":tail.quantile(.50).item(),
            "per_utterance_max_abs_p95":tail.quantile(.95).item(),
            "per_utterance_max_abs_max":tail.max().item()}


@torch.no_grad()
def study(seed,root,train,test):
    pp=root/f"parent{seed}.pt"
    ids=root/f"ids{seed}.npy"
    assert (sha(pp.read_bytes()),sha(ids.read_bytes()))==EXPECTED[seed]
    model=make_model("original",seed).eval()
    model.load_state_dict(torch.load(pp,weights_only=True))
    model.double()
    samples=train[torch.from_numpy(np.load(ids)).flatten()].double()
    assert len(samples)==1152
    train_marks,drives=collection(model,samples)
    test_marks,_=collection(model,test)
    # Per-layer, per-neuron 99.5th percentile across train examples and time.
    limit=drives.abs().reshape(-1,len(model.cells),model.cells[0].width).quantile(.995,dim=0)
    assert (torch.tanh(limit)<1).all()
    w=model.cells[0].input_projection.weight
    target=samples @ w.T
    gold=test @ w.T
    inverses=[torch.linalg.pinv(c.input_projection.weight.T) for c in model.cells]
    scores={}
    for dtype in DTYPES:
        train_q=train_marks.to(dtype).double()
        test_q=test_marks.to(dtype).double()
        bounded=torch.cat([bounded_inverse(model,b,limit,inverses) for b in test_q.split(48)])
        ridge=causal_ridge(train_q,target,test_q)
        scores[str(dtype)]={"bounded_analytic":metrics(bounded,gold), "causal_ridge":metrics(ridge,gold)}
    return {"seed":seed,"train_exposures":len(samples),"test_utterances":len(test),
            "training_absolute_drive_quantile":limit.tolist(),
            "mean_by_frame":metrics(target.mean(0,keepdim=True),gold),"scores":scores}


def main():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    root=Path(".")
    train,_,test,_,src=read_inputs(root/"corpus")
    assert src["archive_sha256"]=="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d"
    result={s:study(s,root,train,test.double()) for s in EXPECTED}
    encoded=json.dumps(result,indent=2,sort_keys=True)
    (root/"bounded_inverse.json").write_text(encoded+"\n")
    print(encoded)


if __name__=="__main__":
    main()
