"""Exact old-logit quadratic retention from sufficient statistics, plus replay cost."""

import argparse
import json
import random
import time

import torch
from torch.nn.functional import one_hot

from adapt import features
from datasets import speech
from model import Encoder
from write import direct


@torch.no_grad()
def session(fold, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(seed)
    x, y, speaker, index, key = speech()
    target = speaker == sorted(set(speaker))[fold]
    keep = (~target) & (index >= 5)
    x = torch.tensor((x - x[keep].mean((0, 1))) / x[keep].std((0, 1)).clip(0.0001), dtype=torch.float32)
    y = torch.tensor(y, dtype=torch.long)
    old, new = x[keep], target & (index >= 5) & (index < 25)
    base = Encoder(x.shape[2]).float()
    direct(base, old, y[keep], True)
    tick = time.process_time()
    bank = features(base, old)
    gram = bank.T @ bank / len(old)
    del bank
    result = dict(
        seed=seed,
        fold=fold,
        source=key,
        gram_bytes=gram.numel() * gram.element_size(),
        build_cpu=time.process_time() - tick,
        arms={},
    )
    # Coefficients are a sensitivity panel, no per-speaker test-time choice.
    weights = [1.0, 2.0, 4.0, 8.0, 16.0]
    random.Random(seed + fold).shuffle(weights)
    for strength in weights:
        start, wall = time.process_time(), time.perf_counter()
        X = features(base, x[new])
        initial = torch.cat([base.head.weight.T, base.head.bias[None]]).double()
        residual = one_hot(y[new], 10).double() - X @ initial
        a = X.T @ X / len(X) + strength * gram + 0.02 * torch.eye(gram.shape[0], dtype=gram.dtype)
        rhs = X.T @ residual / len(X)
        step = torch.linalg.solve(a, rhs)
        new_head = initial + step
        idx = index < 5
        # Same Head FP32 publication convention as adapt.py.
        raw = features(base, x[idx])[:, :-1].float()
        pred = torch.nn.functional.linear(
            raw, new_head[:-1].T.float().contiguous(), new_head[-1].float()
        )
        good = pred.argmax(1) == y[idx]
        row = dict(
            old=int(good[~target[idx]].sum()),
            new=int(good[target[idx]].sum()),
            cpu=time.process_time() - start,
            wall=time.perf_counter() - wall,
        )
        # Audit outside the timer using old training data. This is not needed to edit.
        predicted = (step * (gram @ step)).sum()
        realized = (features(base, old) @ step).square().sum() / len(old)
        if abs(predicted - realized) > 1e-11 or (a @ step - rhs).abs().max() > 1e-11:
            raise ArithmeticError("old score or stationarity mismatch")
        row.update(
            old_mse=float(realized),
            replay_error=float(abs(predicted - realized)),
            normal_error=float((a @ step - rhs).abs().max()),
        )
        result["arms"][str(int(strength))] = row
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fold", type=int, choices=range(6))
    ap.add_argument("seed", type=int)
    args = ap.parse_args()
    print(json.dumps(session(args.fold, args.seed), allow_nan=False))
