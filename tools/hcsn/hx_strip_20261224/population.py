"""Exact two-hit refractory readout for one fresh population experiment per frame."""

import argparse
import hashlib
import json
from math import sqrt
import random
import time

import torch
from torch.nn.functional import cross_entropy

from datasets import load
from model import Encoder
from renewal import Reset


class Population(Encoder):
    def __init__(self, features, obs):
        super().__init__(features, mode="tanh")
        self.obs = obs

    def response(self, x):
        if self.obs == "linear":
            return (0.24 - x) / 0.82

        def hit(t, u):
            width = 0.3 * sqrt(t)
            drift = -0.0132

            def phi(y):
                return torch.erfc(-y / sqrt(2)) * 0.5

            return phi((-u - drift * t) / width) + torch.exp(-2 * drift * u / 0.09) * phi(
                (-u + drift * t) / width
            )

        total = hit(0.4, x)
        if self.obs == "cumulative":
            return total
        window = total - hit(0.2, x)
        if self.obs == "single":
            return window
        if self.obs != "renewal":
            raise ValueError(self.obs)
        return window + hit(0.2, 2 * x)

    def layer(self, drive):
        x = 0.24 - 0.205 * drive.tanh()
        targets = 0.4 * (self.response(x) - self.response(x.new_tensor(0.24)))
        state = torch.zeros_like(targets[:, 0])
        values = []
        for b in targets.unbind(1):
            state = 0.2 * state + 0.8 * b
            values.append(state / 0.1)
        return torch.stack(values, 1)


def check():
    net = Population(2, "renewal").double()
    oracle = Reset(-0.0132, 0.3, 0.2)
    x = torch.linspace(0.035, 0.445, 129, dtype=torch.float64, requires_grad=True)
    y = net.response(x)
    g = torch.autograd.grad(y.sum(), x)[0]
    reference = torch.tensor([oracle.refractory(0.4, x0) for x0 in x.tolist()], dtype=x.dtype)
    err = (torch.stack([y.detach(), g], 1) - reference).abs().amax(0)
    if err.max() > 1e-11:
        raise ArithmeticError(err)
    return err.tolist()


def trial(task, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, y, e, z, key = load(task)
    order = torch.Generator().manual_seed(seed + 333)
    batches = [torch.randperm(len(y), generator=order).split(256) for _ in range(18)]
    result = dict(task=task, seed=seed, source=key, eval=len(z), oracle=check(), arms={})
    names = ["linear", "single", "renewal", "cumulative"]
    random.Random(seed).shuffle(names)
    warm = torch.ones(1, requires_grad=True)
    warm.sum().backward()
    torch.optim.AdamW([warm]).step()
    for name in names:
        torch.manual_seed(seed)
        start = time.process_time()
        net = Population(x.shape[-1], name).float()
        opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
        for batches_in_epoch in batches:
            for idx in batches_in_epoch:
                opt.zero_grad(set_to_none=True)
                loss = cross_entropy(net(x[idx]), y[idx])
                loss.backward()
                opt.step()
        with torch.no_grad():
            scores = net.eval()(e)
            pred = scores.argmax(1)
            if not scores.isfinite().all() or net(e, clamp=True).std(0).max() != 0:
                raise ArithmeticError("invalid readout")
            result["arms"][name] = dict(
                correct=int((pred == z).sum()),
                cpu=time.process_time() - start,
                predictions=hashlib.sha256(pred.numpy().astype("u1").tobytes()).hexdigest(),
            )
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=["pen", "digits", "speech"])
    ap.add_argument("seed", type=int)
    args = ap.parse_args()
    print(json.dumps(trial(args.task, args.seed), allow_nan=False))
