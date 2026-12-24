"""Matched 8-frame tests of persistent population cells with a closed-form head or BP."""

import argparse
from hashlib import sha256
import json
import random
import time

import torch
from torch import nn
from torch.nn.functional import cross_entropy, one_hot

from cohort import Transport
from datasets import load
from model import Encoder
from quality import SEEDS, sensors
from write import solve

MODES = ["dual", "put", "call", "absorbed", "open", "reset_only", "fresh", "hx", "lif", "tanh"]


class Cascade(Encoder):
    def __init__(self, features, mode, classes, width=24, steps=8):
        ordinary = mode in ("hx", "lif", "tanh")
        super().__init__(features, steps=steps, width=width, mode=mode if ordinary else "tanh")
        self.transport = None if ordinary else Transport(mode, steps)
        if classes != 10:
            self.head = nn.Linear(steps * width, classes)

    def layer(self, d):
        if self.transport is not None:
            return self.transport(d)
        return super().layer(d)

    def encode(self, x):
        for block in self.blocks:
            x = self.layer(block(x))
        return x.flatten(1)


def task_data(task):
    if task != "har":
        return load(task)
    x, y, e, z, k, _ = sensors()
    m = x.mean((0, 1))
    s = x.std((0, 1), correction=0).clamp_min(1e-4)
    return (x - m) / s, y, (e - m) / s, z, k


def digest(pred):
    return sha256(pred.numpy().astype("u1").tobytes()).hexdigest()


@torch.no_grad()
def linear(net, x, y, e, z):
    train = torch.cat([net.encode(v) for v in x.split(512)]).double()
    features = torch.cat([net.encode(v) for v in e.split(512)]).double()
    scale = train.std(0, correction=0).clamp_min(1e-4)
    w, b = solve(train / scale, one_hot(y, net.head.out_features).double(), 0.02)
    value = features / scale @ w + b
    if not value.isfinite().all():
        raise ArithmeticError("ridge")
    pred = value.argmax(1)
    return dict(correct=int((pred == z).sum()), pred=digest(pred))


def trial(task, seed, epochs, arms, factory=Cascade):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, y, e, z, k = task_data(task)
    g = torch.Generator().manual_seed(seed + 333)
    orders = [torch.randperm(len(x), generator=g).split(256) for _ in range(epochs)]
    warm = nn.Linear(2, 2)
    warm(torch.ones(2, 2)).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    # Warm the shared, immutable table outside the per-model training clock.
    if any(a not in ("hx", "tanh", "lif") for a in arms):
        Transport("dual")
    order = arms.copy()
    random.Random(seed).shuffle(order)
    result = dict(task=task, seed=seed, source=k, n=len(y), eval=len(z), epochs=epochs, arms={})
    for mode in order:
        torch.manual_seed(seed)
        cpu = time.process_time()
        net = factory(x.shape[2], mode, int(y.max()) + 1).float()
        if epochs:
            opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
            for ids in orders:
                for r in ids:
                    opt.zero_grad(set_to_none=True)
                    cross_entropy(net(x[r]), y[r]).backward()
                    opt.step()
            with torch.no_grad():
                score = net.eval()(e)
                if not score.isfinite().all():
                    raise ArithmeticError("nonfinite evaluation")
                pred = score.argmax(1)
                row = dict(correct=int((pred == z).sum()), pred=digest(pred))
        else:
            row = linear(net, x, y, e, z)
        row.update(cpu=time.process_time() - cpu)
        with torch.no_grad():
            if net(e[:16], clamp=True).std(0).max() != 0:
                raise ArithmeticError("bypass")
        result["arms"][mode] = row
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=["har", "digits", "pen", "speech"])
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("--epochs", type=int, choices=[0, 18], default=0)
    p.add_argument("--arms", nargs="+", choices=MODES, default=MODES)
    args = p.parse_args()
    print(json.dumps(trial(args.task, args.seed, args.epochs, args.arms), allow_nan=False))
