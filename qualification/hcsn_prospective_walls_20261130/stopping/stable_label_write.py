"""Cancellation-resistant finite changes of the same fixed-coefficient wall polynomial."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch

from ordinary_label_write import (blocks, compile_graph, deployment, features, inputs,
                                  metrics, ridge, timed)
from transition_timing import Layer


def stable_response(layer, difference, p0):
    """Evaluate f(P)-f(P0) through exact ordered product differences before rounding."""
    h = torch.expm1(difference)
    m = (p0*h).sum(-1, keepdims=True)
    change = p0*(h-m)/(1+m)
    edited = p0 + change
    eye = torch.eye(4, dtype=p0.dtype)
    ref_powers, delta_powers = [eye,p0], [torch.zeros_like(change),change]
    for _ in range(2,layer.width):
        delta_powers.append(delta_powers[-1]@edited+ref_powers[-1]@change)
        ref_powers.append(ref_powers[-1]@p0)
    ref_stride = ref_powers[-1]@p0
    delta_stride = delta_powers[-1]@edited+ref_powers[-1]@change
    stride = ref_stride+delta_stride
    coeffs = layer.blocks.to(p0.dtype)
    ref_blocks = (coeffs@torch.stack(ref_powers).flatten(1)).reshape(-1,4,4)
    delta_blocks = (coeffs@torch.stack(delta_powers).flatten(1)).reshape(len(coeffs),*change.shape)
    ref, delta = ref_blocks[-1], delta_blocks[-1]
    for index in range(len(coeffs)-2,-1,-1):
        delta = delta@stride+ref@delta_stride+delta_blocks[index]
        ref = ref@ref_stride+ref_blocks[index]
    return layer.gain*delta


def stable_scores(layer, delta, p0, scale, x):
    a = torch.as_tensor(x, dtype=p0.dtype)
    a = torch.nn.functional.pad(a,(0,(-a.shape[1])%3))
    kernel = stable_response(layer,delta,p0)/scale
    values = torch.einsum("ngk,gcik->nci",a.reshape(len(a),-1,3),kernel[...,:3])
    return values.reshape(len(a),-1)[:,:6].numpy()


def compare(layer,splits,passage):
    train,y_train,_ = splits[0]
    test,y,subjects = splits[1]
    train = features(train,passage)
    x = features(test,passage)
    target = blocks(ridge(train,y_train))
    del train
    scale = 1/256
    logits, _ = compile_graph(layer,layer.current+scale*target)
    del target
    base = torch.from_numpy(np.log(np.eye(4)+layer.q/layer.gamma))
    p0 = base.softmax(-1)
    diff = logits-base
    reference = deployment(layer,logits,base,scale,x,torch.float64)
    paths = {"conventional_absolute_fp32":lambda:deployment(layer,logits,base,scale,x,torch.float32),
             "stable_absolute_fp32":lambda:stable_scores(layer,logits.float()-base.float(),p0.float(),scale,x),
             "stable_residual_fp64":lambda:stable_scores(layer,diff,p0,scale,x)}
    for name,kind in (("fp32",torch.float32),("fp16",torch.float16),("bf16",torch.bfloat16)):
        packed = diff.to(kind)
        paths["stable_residual_"+name] = lambda packed=packed:stable_scores(layer,packed.float(),p0.float(),scale,x)
    rows = {}
    for name,fn in paths.items():
        scores,wall = timed(fn,3)
        gap=scores-reference
        rows[name]=dict(max_score_difference=float(abs(gap).max()),rms_score_difference=float(np.mean(gap**2)**.5),
                        changed_classes=int(np.sum(scores.argmax(1)!=reference.argmax(1))),
                        correct=int(np.sum(scores.argmax(1)==y)),inference=wall)
    return dict(fixed_finite_passage=passage,examples=len(y),float64_physical=metrics(reference,y,subjects),
                min_stored_logit_change=float(abs(diff).min()),max_stored_logit_change=float(abs(diff).max()),
                variants=rows)


if __name__ == "__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("archive",type=Path)
    arg.add_argument("--representation",choices=("ordinary","augmented"),required=True)
    args=arg.parse_args()
    if any(os.environ.get(k)!="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")):
        raise RuntimeError("use one CPU thread")
    torch.set_num_threads(1)
    data=inputs(args.archive)
    layer=Layer()
    layer.prepare_direct()
    with torch.no_grad():
        print(json.dumps(compare(layer,data,args.representation=="augmented"),indent=2,allow_nan=False))
