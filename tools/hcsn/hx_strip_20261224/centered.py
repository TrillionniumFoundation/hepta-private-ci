"""Stabilize the programmed two-layer map by centering by frame and isolating cancellation."""

import argparse
import json
import time

import torch

from balance import Innovations
from program import Program, teacher, compress, response, stats, panel
from quality import SEEDS


class Mixed(Program):
    """Store the matrices as FP32. Form only the centered boundary residuals in FP64."""

    def reduce(self):
        self.first.float()
        self.second.float()
        self.head.float()
        return self

    def encode(self, x, clamp=False):
        def delta(d):
            return (self.cell(d.double()) - self.rest).float()

        a = delta(self.first(x))
        z = delta(self.second(torch.zeros_like(a) if clamp else a))
        return z.flatten(1)


@torch.no_grad()
def run(task, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, y, e, z, key = panel(task)
    x, e = x.double(), e.double()
    cell = Innovations("dual", 8)
    rest, J = response(cell)
    start = time.process_time()
    w, b = teacher(x, y)
    mu = x.mean(0)
    intercept = b + (mu[..., None] * w).sum((0, 1))
    setup = time.process_time() - start
    raw = e.flatten(1) @ w.flatten(0, 1) + b
    e = e - mu
    outputs = []
    for width in ([24, 40] if task == "fusion" else [24]):
        start = time.process_time()
        G, H, bias, loss = compress(x, w, b, width)
        prep = setup + time.process_time() - start
        compressed = (e @ G).flatten(1) @ H.flatten(0, 1) + intercept
        err = float(abs(raw - compressed).max())
        if width >= min(x.size(2), 8 * int(y.max())) and err > 1e-9:
            raise ArithmeticError("insufficient numerical rank")
        log = dict(
            width=width, reference=stats(compressed, z), projection=loss, teacher_max=err, arms=[]
        )
        for eps in (0.025, 0.0025, 0.00025, 0.000025, 0.0000025):
            start = time.process_time()
            net = Mixed(cell, rest, J, G, H, intercept, eps, seed).reduce()
            cost = prep + time.process_time() - start
            a = torch.cat([net(v.float()) for v in e.split(256)])
            mismatch = float(abs(a - compressed).max())
            diff = int((a.argmax(1) != compressed.argmax(1)).sum())
            # A direct algebra check isolates the nonlinear approximation from the factorization.
            hidden = J @ J @ (e @ net.first.weight.double().T @ net.second.weight.double().T)
            tangent = hidden.flatten(1) @ net.head.weight.double().T + net.head.bias.double()
            lin_err = float(abs(tangent - compressed).max())
            if lin_err > 1e-4:
                raise ArithmeticError("programmed linearization")
            log["arms"].append(
                dict(
                    eps=eps,
                    score=stats(a, z),
                    changed=diff,
                    max_error=mismatch,
                    linearization=lin_err,
                    cpu_fit=cost,
                )
            )
        outputs.append(log)
    return dict(task=task, seed=seed, source=key, teacher=stats(raw, z), widths=outputs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=["digits", "pen", "speech", "har", "fusion"])
    p.add_argument("seed", type=int, choices=SEEDS)
    args = p.parse_args()
    print(json.dumps(run(args.task, args.seed), allow_nan=False))
