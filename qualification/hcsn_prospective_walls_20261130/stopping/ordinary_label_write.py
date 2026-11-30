"""Compile a fixed-feature classifier learned from ordinary labels into directed wall weights."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import shutil
import statistics
import time
from zipfile import ZipFile

import numpy as np
import torch
from scipy.special import ndtr

from chain_response import coupled_grid
from transition_timing import Layer


DIGEST = "c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031"
timer = time.perf_counter


def inputs(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("unexpected public input archive")
    splits = []
    with ZipFile(path) as outer, tempfile.TemporaryFile() as temp:
        with outer.open("UCI HAR Dataset.zip") as stream:
            shutil.copyfileobj(stream, temp)
        temp.seek(0)
        with ZipFile(temp) as z:
            for split in ("train", "test"):
                folder = f"UCI HAR Dataset/{split}/"
                def load(prefix, dtype):
                    with z.open(folder + f"{prefix}_{split}.txt") as stream:
                        return np.loadtxt(stream, dtype=dtype)
                splits.append((load("X", float), load("y", int)-1, load("subject", int)))
    if set(splits[0][2]) & set(splits[1][2]):
        raise ValueError("subject leakage")
    return splits


def features(x, fixed_passage):
    cols = [x]
    if fixed_passage:
        cols.append(2*ndtr(-np.logaddexp(0, x)))
    cols.append(np.ones((len(x), 1)))
    return np.column_stack(cols)


def ridge(x, y):
    gram = x.T @ x
    gram.flat[::len(gram)+1] += 1.
    gram[-1,-1] -= 1.
    return np.linalg.solve(gram, x.T @ np.eye(6)[y])


def blocks(w):
    padded = np.pad(w, ((0,(-len(w)) % 3), (0,2)))
    group = padded.reshape(-1,3,2,4).transpose(0,2,3,1)
    return np.concatenate([group, -group.sum(-1, keepdims=True)], axis=-1)


def compile_graph(layer, target):
    """Batched contour solve with a winding check for each spectrum and branch."""
    ids = target.shape[:2]
    b = target.reshape(-1,4,4)
    if np.max(abs(b.sum(-1)-layer.f(0))) > 1e-10:
        raise ValueError("constant-mode violation")
    spectrum = np.linalg.eigvals(b)
    covered = np.zeros_like(spectrum.real)
    q = np.zeros_like(b, dtype=complex)
    eye = np.eye(4)
    for z, _, w, dw in layer.contour.branches:
        shifted = w[None,:,None]-spectrum[:,None,:]
        winding = np.angle(np.roll(shifted,-1,axis=1)/shifted).sum(axis=1)/(2*np.pi)
        n = np.rint(winding)
        if np.max(abs(winding-n)) > 1e-8 or (n<0).any() or (n>1).any():
            raise ValueError("unstable branch")
        covered += n
        for zi, wi, dwi in zip(z, w, dw):
            q -= zi*dwi*np.linalg.inv(wi*eye-b)
    if (covered != 1).any() or np.max(abs(q.imag)) > 1e-8:
        raise ValueError("branch coverage or realness failure")
    q = q.real
    if np.max(abs(q.sum(-1))) > 1e-9:
        raise ValueError("rate balance failure")
    p = eye + q/layer.gamma
    if p.min() <= 0:
        raise ValueError("nonpositive transition probability")
    logits = torch.from_numpy(np.log(p).reshape(*ids,4,4))
    return logits, float(p.min())


def response(layer, logits):
    p = logits.softmax(-1)
    ident = torch.eye(4, dtype=p.dtype).expand_as(p)
    powers = [ident, p]
    for _ in range(2, layer.width):
        powers.append(powers[-1] @ p)
    all_powers = torch.stack(powers).flatten(1)
    terms = (layer.blocks.to(p.dtype) @ all_powers).reshape(len(layer.blocks), *p.shape)
    stride = powers[-1] @ p
    out = terms[-1]
    for term in terms[:-1].flip((0,)):
        out = out @ stride + term
    return layer.gain * out


def deployment(layer, logits, reference_logits, scale, x, dtype, return_kernel=False):
    baseline = reference_logits.to(dtype).expand_as(logits).contiguous()
    base = response(layer, baseline)
    data = torch.as_tensor(x, dtype=dtype)
    data = torch.nn.functional.pad(data,(0,(-x.shape[1])%3))
    kernel = (response(layer, logits.to(dtype))-base)/scale
    values = torch.einsum("ngk,gcik->nci",data.reshape(len(data),-1,3),kernel[...,:3])
    scores = values.reshape(len(data),-1)[:,:6].numpy()
    return (scores, kernel.numpy()) if return_kernel else scores


def timed(fn, reps=5):
    out = None
    times = []
    for _ in range(reps):
        start = timer()
        out = fn()
        times.append(timer()-start)
    return out, dict(median_s=statistics.median(times),samples_s=times)


def metrics(scores, y, people):
    prediction = scores.argmax(1)
    subjects = [float(np.mean(prediction[people==s] == y[people==s])) for s in np.unique(people)]
    return dict(samples=len(y),correct=int(np.sum(prediction==y)),accuracy=float(np.mean(prediction==y)),
                subjects=len(subjects),subject_macro_accuracy=float(np.mean(subjects)),
                per_subject_accuracy=subjects)


def study(layer, splits, passage):
    train,y_train,individual_train = splits[0]
    test,y_test,individual_test = splits[1]
    x_train, x_test = (features(x,passage) for x in (train,test))
    w, fit_time = timed(lambda:ridge(x_train,y_train),3)
    target = blocks(w)
    attempts = []
    ref_logits = torch.from_numpy(np.log(np.eye(4)+layer.q/layer.gamma))
    ref = response(layer,ref_logits).numpy()
    for exponent in (8,10,12):
        scale = 2.**(-exponent)
        start = timer()
        try:
            logits, minimum = compile_graph(layer, layer.current+scale*target)
            kernel = response(layer, logits).numpy()
            error = float(np.max(abs(kernel-ref-scale*target)))
            if error > 1e-8:
                raise ValueError("forward response accuracy failure")
        except ValueError as e:
            attempts.append(dict(scale=scale,rejected=str(e),seconds=timer()-start))
            continue
        attempts.append(dict(scale=scale,minimum_transition_probability=minimum,
                             forward_max_differential_error=error,seconds=timer()-start))
        break
    else:
        return dict(compiled=False,attempts=attempts)
    train_score = deployment(layer,logits,ref_logits,scale,x_train,torch.float64)
    fitted_test, ridge_infer = timed(lambda:x_test@w)
    double, graph_infer64 = timed(lambda:deployment(layer,logits,ref_logits,scale,x_test,torch.float64))
    single, graph_infer32 = timed(lambda:deployment(layer,logits,ref_logits,scale,x_test,torch.float32))
    # Compare to a physically instantiated unedited model with identical batch layout.
    initial = ref_logits.expand_as(logits).contiguous()
    zero = deployment(layer,initial,ref_logits,scale,x_test,torch.float64)
    differential_magnitude = np.linalg.norm(target[...,:3],axis=(-1,-2))
    nonzero = np.argwhere(differential_magnitude>0)
    picks = nonzero[[0,len(nonzero)//2,-1]]
    physical = []
    for nx, nt in ((250,350),(600,850)):
        base_pde = coupled_grid(layer.q,nx,nt)
        for g,c in picks:
            probs = logits[g,c].softmax(-1).numpy()
            q = layer.gamma*(probs-np.eye(4))
            measured = coupled_grid(q,nx,nt)-base_pde
            delta = scale*target[g,c]
            physical.append(dict(group=int(g),class_bank=int(c),space=nx,time=nt,
                                 max_target=float(np.max(abs(delta))),
                                 max_differential_error=float(np.max(abs(measured-delta)))))
    def differences(result):
        return dict(max_score_difference=float(np.max(abs(result-fitted_test))),
                    rms_score_difference=float(np.sqrt(np.mean((result-fitted_test)**2))),
                    changed_predictions=int(np.sum(result.argmax(1)!=fitted_test.argmax(1))))
    return dict(compiled=True,fixed_finite_passage=passage,ordinary_label_ridge_fit=fit_time,
                feature_columns_with_bias=x_train.shape[1],groups=target.shape[0],
                physical_blocks=int(np.prod(target.shape[:2])),stored_logits=logits.numel(),
                effective_ridge_coefficients=int(w.size),maximum_ridge_coefficient=float(np.max(abs(w))),
                attempts=attempts,training_graph=metrics(train_score,y_train,individual_train),
                original_ridge_test=metrics(fitted_test,y_test,individual_test),
                graph_float64_test=metrics(double,y_test,individual_test),
                graph_float32_test=metrics(single,y_test,individual_test),
                float64_difference=differences(double),float32_difference=differences(single),
                unedited_max_score_abs=float(np.max(abs(zero))),
                unedited_test=metrics(zero,y_test,individual_test),
                original_ridge_inference=ridge_infer,graph_inference_float64=graph_infer64,
                graph_inference_float32=graph_infer32,physical_replays=physical)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    args = parser.parse_args()
    if any(os.environ.get(k)!="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")):
        raise RuntimeError("use one CPU thread")
    torch.set_num_threads(1)
    split = inputs(args.archive)
    if [(len(y),len(set(s))) for _,y,s in split] != [(7352,21),(2947,9)]:
        raise ValueError("different official sample splits")
    layer = Layer()
    start = timer()
    layer.prepare_direct()
    setup = timer()-start
    with torch.no_grad():
        print(json.dumps(dict(source_sha256=DIGEST,torch=torch.__version__,numpy=np.__version__,
             common_contour_preprocessing_s=setup,
             original_train_test_subjects_disjoint=True,results=[study(layer,split,p) for p in (False,True)]),
             indent=2,allow_nan=False))
