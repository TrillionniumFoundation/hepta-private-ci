"""Actor-disjoint acted-expression tests with a crossed visual pairing control."""

import argparse
from functools import lru_cache
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import random
import time

import numpy as np
import torch
from torch import nn
from torch.nn.functional import cross_entropy, one_hot

from balance import Balanced, basis
from clips import assignments, LABELS, SCRIPTS, NEW
from cohort_fit import digest
from model import Attention
from quality import SEEDS
from write import solve

MODES = ["white_dual", "dual", "fresh", "hx", "lif", "tanh", "attention"]
EXTRA = ["white_put", "white_call", "white_reset_only", "diag_ssm", "tangent"]
KEYS = dict(A="audio", I="still", V="motion", T="text")
ALL = "AIVT"


def data():
    info = json.loads(Path(__file__).with_name("media.json").read_text())
    with np.load(Path(os.environ["AV_CACHE"]) / "panel.npz", allow_pickle=False) as inp:
        if set(inp) != set(info["digests"]):
            raise ValueError("decoder schema")
        for k, v in inp.items():
            if sha256(v.tobytes()).hexdigest() != info["digests"][k]:
                raise ValueError(k)
        a = {k: torch.from_numpy(inp[v]) for k, v in KEYS.items()}
        y, g, u = [torch.from_numpy(inp[k]) for k in ("target", "group", "actor")]
    z = torch.tensor([(SCRIPTS + [NEW]).index(s) for _, _, s, _ in assignments()])
    for r, n in enumerate([1008, 144, 288, 96]):
        t = g == r
        if t.sum() != n or not (y[t].reshape(-1, 6) == torch.arange(6)).all():
            raise ValueError("unbalanced block")
        for v in (u, z):
            if v[t].reshape(-1, 6).diff(dim=1).any():
                raise ValueError("pairing")
        if r in [1, 2] and torch.isin(u[t], u[g < r]).any():
            raise ValueError("speaker crossover")
    if not torch.equal(u[g == 2].unique(), u[g == 3].unique()):
        raise ValueError("script transfer actors")
    if not (z[g == 3] == 8).all() or (z[g != 3] == 8).any():
        raise ValueError("held-out script")
    for k, v in a.items():
        fit = v[g == 0].double()
        scale = fit.std((0, 1), correction=0)
        # Ignore channels not seen in the training alphabet.
        useful = scale > 1e-6
        v = ((v - fit.mean((0, 1))) / scale.clamp_min(1e-6)).clamp(-5, 5) * useful
        a[k] = (v * math.sqrt(34 / int(useful.sum()))).float()
    return a, y, z, g, u, info["manifest"]


def join(a, keys, shift=0):
    def view(k):
        v = a[k]
        if k not in keys:
            return torch.zeros_like(v)
        if shift and k in "IV":
            return v.unflatten(0, (-1, 6)).roll(shift, 1).flatten(0, 1)
        return v

    return torch.cat([view(k) for k in KEYS], -1)


class SelfAttention(Attention):
    def __init__(self, d):
        super().__init__(d, width=15)
        self.head = nn.Linear(120, 6)

    def encode(self, x):
        return self.block(self.embed(x) + self.pos).flatten(1)


class Raw:
    def encode(self, x):
        return x.flatten(1)


class Diagonal(Balanced):
    """Trainable stable diagonal state transition at both depths."""

    def __init__(self):
        super().__init__(136, "tanh", 6)
        self.logit = nn.Parameter(torch.logit(torch.linspace(0.1, 0.94, 24)).repeat(2, 1))

    def encode(self, x):
        for block, a in zip(self.blocks, self.logit.sigmoid()):
            d = block(x)
            h = torch.zeros_like(d[:, 0])
            terms = []
            for v in d.unbind(1):
                h = a * h + (1 - a) * v
                terms.append(h.tanh())
            x = torch.stack(terms, 1)
        return x.flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


@lru_cache(1)
def tangent():
    from balance import Innovations

    layer = Innovations("dual", 8)
    d = torch.zeros(8, dtype=torch.double)

    def field(x):
        return layer(x[None, :, None]).view(-1)

    with torch.enable_grad():
        jac = torch.autograd.functional.jacobian(field, d)
    if jac.triu(1).count_nonzero():
        raise ValueError("noncausal derivative")
    return field(d).view(1, 8, 1), jac


class Tangent(nn.Module):
    def __init__(self):
        super().__init__()
        intercept, jac = tangent()
        self.register_buffer("c", intercept.clone())
        self.register_buffer("jac", jac.clone())

    def forward(self, x):
        return self.c + self.jac @ x


def model(mode, seed, *, moments_first=True):
    torch.manual_seed(seed)
    if mode == "raw":
        return Raw()
    if mode == "attention":
        return SelfAttention(136)
    if mode == "diag_ssm":
        return Diagonal()
    if mode == "tangent":
        net = Balanced(136, "dual", 6)
        net.transport = Tangent()
        return net.float()
    net = Balanced(136, mode, 6).float()
    # The primary panel was fit while the two independent reductions were
    # recorded in this order. Keep the original FP32 backward accumulation order.
    if mode in ("white_dual", "dual", "fresh"):
        block = net.transport.transport if mode == "white_dual" else net.transport
        block.fields.moments_first = moments_first
    return net


def fit(net, x, y, orders, classes=6):
    # Evaluation returns the same score interface for both optimizers.
    if orders:
        opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
        for epoch in orders:
            for ids in epoch:
                opt.zero_grad(set_to_none=True)
                cross_entropy(net(x[ids]), y[ids]).backward()
                opt.step()
        net.eval()
        return net
    with torch.no_grad():
        if isinstance(net, nn.Module):
            net.eval()
        v = torch.cat([net.encode(b) for b in x.split(256)]).double()
        s = v.std(0, correction=0).clamp_min(1e-4)
        w, b = solve(v / s, one_hot(y, classes).double(), 0.02)
        return lambda t: (net.encode(t).double() / s) @ w + b


@torch.no_grad()
def predict(score, x):
    v = torch.cat([score(block) for block in x.split(256)])
    if not v.isfinite().all():
        raise ArithmeticError("invalid prediction")
    return v.argmax(1)


def counts(p, y, g, u):
    ok = (p == y).long()
    out = dict(
        valid=int(ok[g == 1].sum()),
        test=int(ok[g == 2].sum()),
        transfer=int(ok[g == 3].sum()),
        pred=digest(p),
    )
    for k, r in [("actors", 2), ("new_actors", 3)]:
        out[k] = [int(ok[(g == r) & (u == i)].sum()) for i in u[g == r].unique()]
    return out


def run(seed, epochs, modes, *, moments_first=True):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    a, y, z, g, u, manifest = data()
    order = torch.Generator().manual_seed(seed + 333)
    orders = [torch.randperm(1008, generator=order).split(256) for _ in range(epochs)]
    arms = modes.copy()
    if not epochs and modes == MODES:
        arms.append("raw")
    random.Random(seed + 77).shuffle(arms)
    warm = nn.Linear(2, 2)
    warm(torch.ones(2, 2)).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    basis("dual")
    for mode in modes:
        if mode.startswith("white_"):
            basis(mode.removeprefix("white_"))
        if mode == "tangent":
            tangent()
    out = dict(seed=seed, epochs=epochs, manifest=manifest, arms={})
    v = g > 0
    for mode in arms:
        rows = {}
        for keys in ([ALL, "A"] if epochs else [ALL, "A", "IV", "I", "V", "T", "AIV"]):
            x = join(a, keys)
            t = time.process_time()
            net = model(mode, seed, moments_first=moments_first)
            score = fit(net, x[~v], y[~v], orders)
            cpu = time.process_time() - t
            p = predict(score, x[v])
            row = counts(p, y[v], g[v], u[v])
            row["cpu_fit"] = cpu
            if keys == "T" and [row[k] for k in ["valid", "test", "transfer"]] != [24, 48, 16]:
                raise ArithmeticError("script leakage")
            if keys == ALL:
                row["params"] = 0 if mode == "raw" else sum(b.numel() for b in net.parameters())
                row["readout"] = 6528 if mode == "raw" else net.head.in_features * 6
                # Evaluate each visual example against all six labels in its actor/script group.
                # Includes the true pair and all five shifts, hence a product-of-marginals control.
                cross = []
                for j in range(6):
                    q = predict(score, join(a, ALL, j)[v])
                    if j == 0 and not torch.equal(q, p):
                        raise ArithmeticError("pair identity")
                    cross.append(q)
                ok = torch.stack(cross) == y[v]
                row["cross"] = [int(ok[:, g[v] == r].sum()) for r in [1, 2, 3]]
                row["cross_actors"] = [
                    int(ok[:, (g[v] == 2) & (u[v] == i)].sum()) for i in u[g == 2].unique()
                ]
                row["mask"] = {}
                for mask in ("A", "IV", "AIV"):
                    q = predict(score, join(a, mask)[v])
                    row["mask"][mask] = [int(((q == y[v]) & (g[v] == r)).sum()) for r in [1, 2, 3]]
            rows[keys] = row
        if not epochs:
            # Predict the spoken script with no text in the input. Exclude WSI from this task.
            x = join(a, "AIV")
            score = fit(model(mode, seed, moments_first=moments_first), x[~v], z[~v], orders, 8)
            p = predict(score, x[g == 2])
            rows["script"] = dict(test=int((p == z[g == 2]).sum()), pred=digest(p))
        out["arms"][mode] = rows
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("--epochs", type=int, choices=[0, 18], default=0)
    p.add_argument("--modes", nargs="+", choices=MODES + EXTRA, default=MODES)
    p.add_argument("--incidence-first", action="store_true")
    args = p.parse_args()
    print(
        json.dumps(
            run(args.seed, args.epochs, args.modes, moments_first=not args.incidence_first),
            allow_nan=False,
        )
    )
