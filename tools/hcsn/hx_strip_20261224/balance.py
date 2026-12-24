"""Fixed causal whitening of the boundary alone, fitted without task data."""

import argparse
import json
from functools import lru_cache

import torch
from torch import nn

from cohort import Transport, evolve
from cohort_fit import Cascade, trial
from quality import SEEDS


@lru_cache(4)
@torch.no_grad()
def basis(mode, steps=8):
    gen = torch.Generator().manual_seed(4713)
    x = 0.65 * torch.randn(4096, steps, 1, generator=gen, dtype=torch.double)
    transport = Transport(mode, steps)
    b = evolve(transport.fields, x, mode)[0].squeeze(2)
    center = b.mean(0)
    v = b - center
    cov = v.T @ v / len(x)
    floor = cov.diag().mean() * 1e-4
    eye = torch.eye(steps, dtype=torch.double)
    L = torch.linalg.cholesky(cov + floor * eye)
    w = torch.linalg.solve_triangular(L, eye, upper=False)
    if not torch.isfinite(w).all() or w.triu(1).count_nonzero():
        raise ArithmeticError("noncausal preconditioner")
    return center, w, cov


class Innovations(nn.Module):
    def __init__(self, mode, steps):
        super().__init__()
        self.transport = Transport(mode, steps)
        center, w, _ = basis(mode, steps)
        self.register_buffer("offset", center[None, :, None].clone())
        self.register_buffer("mix", w.clone())

    def forward(self, drive):
        t = self.transport
        b, _, _ = evolve(t.fields, drive, t.mode)
        return self.mix @ (b - self.offset)


class Balanced(Cascade):
    def __init__(self, features, mode, classes, width=24, steps=8):
        raw = mode.removeprefix("white_")
        super().__init__(features, raw, classes, width, steps)
        if raw != mode:
            self.transport = Innovations(raw, steps)


def check():
    torch.set_num_threads(1)
    torch.manual_seed(315)
    rows = {}
    for mode in ["dual", "call", "put", "fresh"]:
        mean, w, c = basis(mode)
        eye = torch.eye(8, dtype=torch.double)
        x = torch.randn(32, 8, 2, dtype=torch.double)
        model = Innovations(mode, 8)
        out = model(x)
        d = x.clone()
        d[:, 4:] = 0
        torch.testing.assert_close(out[:, :4], model(d)[:, :4], atol=0, rtol=0)
        back = torch.linalg.solve_triangular(w, out, upper=False) + mean[None, :, None]
        raw = evolve(model.transport.fields, x, mode)[0]
        err = float((back - raw).abs().max())
        if err > 1e-12:
            raise ArithmeticError("path inversion")
        rows[mode] = dict(
            original=float(torch.linalg.cond(c)),
            whitened=float(torch.linalg.cond(w @ c @ w.T)),
            defect=float((w @ c @ w.T - eye).abs().max()),
            inversion=err,
            causal=True,
        )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=["har", "digits", "pen", "speech", "check"])
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("--epochs", type=int, choices=[0, 18], default=0)
    p.add_argument("--arms", nargs="+", default=["white_dual", "white_fresh"])
    args = p.parse_args()
    if args.task == "check":
        result = check()
    else:
        for mode in args.arms:
            basis(mode.removeprefix("white_"))
        result = trial(args.task, args.seed, args.epochs, args.arms, factory=Balanced)
    print(json.dumps(result, allow_nan=False))
