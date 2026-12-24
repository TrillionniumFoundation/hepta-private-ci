"""Leave a speaker out, then adapt on a disjoint twenty clips per digit.

No saved checkpoint or speaker metadata beyond corpus fold IDs is required.
"""

import argparse
from copy import deepcopy
import json
import random
import time

import torch
from torch.nn.functional import one_hot

from datasets import speech
from model import Encoder
from write import direct


def features(net, batch):
    for block in net.blocks:
        batch = net.layer(block(batch))
    return torch.cat((batch.flatten(1), torch.ones_like(batch[:, 0, :1])), 1).double()


def fit_update(x, residual, anchors, mode):
    # Objective normalized by sample count, not number of classes.
    old = anchors.T @ anchors / len(anchors)
    eye = torch.eye(x.shape[1], dtype=x.dtype)
    a = x.T @ x / len(x) + 0.02 * eye
    b = x.T @ residual / len(x)
    if mode == "project":
        u = torch.linalg.eigh(old).eigenvectors[:, :-48]
        update = u @ torch.linalg.solve(u.T @ a @ u, u.T @ b)
        opt_err = (u.T @ (a @ update - b)).abs().max()
    else:
        if mode in ("anchor", "adam_head"):
            a = a + old
        if mode == "adam_head":
            update = torch.zeros_like(b, requires_grad=True)
            opt = torch.optim.Adam([update], lr=0.003)
            for _ in range(60):
                opt.zero_grad(set_to_none=True)
                ((update * (0.5 * a @ update - b)).sum()).backward()
                opt.step()
            update = update.detach()
        elif mode in ("anchor", "plain"):
            update = torch.linalg.solve(a, b)
        else:
            raise ValueError(mode)
        opt_err = (a @ update - b).abs().max()
    return update, float(opt_err)


def adapt(fold, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(seed)
    x, y, speaker, index, key = speech()
    target = speaker == sorted(set(speaker))[fold]
    keep = (~target) & (index >= 5)
    x = torch.tensor((x - x[keep].mean((0, 1))) / x[keep].std((0, 1)).clip(0.0001), dtype=torch.float32)
    y = torch.tensor(y, dtype=torch.long)
    old = x[keep]
    new = target & (index >= 5) & (index < 25)
    z, labels = x[new], one_hot(y[new], 10).double()
    eval_old, eval_new = (~target) & (index < 5), target & (index < 5)
    gen = torch.Generator().manual_seed(seed + 456)
    anchors = old[torch.randperm(len(old), generator=gen)[:200]]
    # All methods receive the identical 200 old anchors and 200 new inputs.
    warm = torch.nn.Linear(1, 1)
    warm(torch.ones(1, 1)).sum().backward()
    torch.optim.Adam(warm.parameters()).step()
    start = time.process_time()
    base = Encoder(x.shape[2]).float()
    direct(base, old, y[keep], True)
    result = dict(seed=seed, fold=fold, corpus=key, base_cpu=time.process_time() - start, arms={})
    names = ["base", "anchor", "plain", "project", "adam_head", "adam_all"]
    random.Random(seed + fold).shuffle(names)
    for mode in names:
        start, tick = time.process_time(), time.perf_counter()
        net = deepcopy(base)
        diag = {}
        if mode == "adam_all":
            with torch.no_grad():
                goal = base(anchors)
            opt = torch.optim.Adam(net.parameters(), lr=0.002)
            inputs = torch.cat([z, anchors])
            originals = [p.detach().clone() for p in net.parameters()]
            for _ in range(60):
                opt.zero_grad(set_to_none=True)
                new_pred, old_pred = net(inputs).chunk(2)
                penalty = sum((p - w).square().sum() for p, w in zip(net.parameters(), originals))
                loss = (
                    (new_pred - labels).square().sum() / len(z)
                    + (old_pred - goal).square().sum() / len(anchors)
                    + 0.02 * penalty
                )
                loss.backward()
                opt.step()
        elif mode != "base":
            with torch.no_grad():
                X, H = features(net, torch.cat([z, anchors])).chunk(2)
                initial = torch.cat([net.head.weight.T, net.head.bias[None]]).double()
                residual = labels - X @ initial
            step, error = fit_update(X, residual, H, mode)
            diag.update(
                normal_error=error,
                retained_rms=float((H @ step).square().mean().sqrt()),
                target_rms=float((X @ step - residual).square().mean().sqrt()),
                amendment_norm=float(step.norm()),
            )
            updated = initial + step
            with torch.no_grad():
                net.head.weight.copy_(updated[:-1].T)
                net.head.bias.copy_(updated[-1])
        with torch.no_grad():
            pred = net(x[index < 5])
            if not pred.isfinite().all():
                raise ArithmeticError("nonfinite prediction")
            good = pred.argmax(1) == y[index < 5]
            diag.update(
                old=int(good[eval_old[index < 5]].sum()),
                new=int(good[eval_new[index < 5]].sum()),
                cpu=time.process_time() - start,
                wall=time.perf_counter() - tick,
            )
        result["arms"][mode] = diag
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fold", type=int, choices=range(6))
    ap.add_argument("seed", type=int)
    args = ap.parse_args()
    print(json.dumps(adapt(args.fold, args.seed), allow_nan=False))
