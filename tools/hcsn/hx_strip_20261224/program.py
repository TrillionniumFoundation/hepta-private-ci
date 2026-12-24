"""Program both shared hidden matrices and a readout from a linear score, without BP."""

import argparse
import json
import time

import torch
from torch import nn
from torch.nn.functional import one_hot

from balance import Innovations
from clips import assignments
from cohort_fit import digest, task_data
from fusion import data, join, ALL
from quality import SEEDS
from write import solve


def panel(task):
    if task == "fusion":
        a, y, _, g, _, identity = data()
        x = join(a, ALL)
        return x[g == 0], y[g == 0], x[g > 0], y[g > 0], identity
    return task_data(task)


def teacher(x, y):
    v = x.flatten(1)
    scale = v.std(0, correction=0).clamp_min(1e-4)
    w, b = solve(v / scale, one_hot(y).double(), 0.02)
    return (w / scale[:, None]).view(8, x.size(2), -1), b


def compress(x, w, b, width):
    n, t, d = x.shape
    mu = x.mean(0)
    h = (x - mu).reshape(-1, d)
    gram = h.T @ h / n + 0.001 * torch.eye(d, dtype=x.dtype)
    root = torch.linalg.cholesky(gram).T
    wide = w.transpose(0, 1).flatten(1)
    u, s, v = torch.linalg.svd(root @ wide, full_matrices=False)
    rank = min(width, d, len(s))
    # Scale both factors so the projected features have unit average second moment
    # (including the feature-space ridge). Zero pad a narrow input up to the same budget.
    G = torch.zeros(d, width, dtype=x.dtype)
    G[:, :rank] = torch.linalg.solve_triangular(root, u[:, :rank], upper=True) * t**0.5
    H = torch.zeros(width, wide.shape[1], dtype=x.dtype)
    H[:rank] = (s[:rank, None] * v[:rank]) / t**0.5
    H = H.view(width, t, -1).transpose(0, 1)
    lin = G @ H
    bias = b + ((w - lin) * mu[..., None]).sum((0, 1))
    error = (w - lin).transpose(0, 1).flatten(1)
    residual = float((root @ error).square().sum())
    tail = float(s[rank:].square().sum())
    bound = t * tail
    measured = float(
        ((x.flatten(1) @ error.view(d, t, -1).transpose(0, 1).flatten(0, 1) + b - bias) ** 2)
        .sum(1)
        .mean()
    )
    if abs(residual - tail) > 1e-10 or measured > bound + 1e-10:
        raise ArithmeticError("rank projection")
    return G, H, bias, dict(rank=rank, tail=tail, bound=bound, train_discrepancy=measured)


def response(cell):
    # 17 forward probes, one rest and two per temporal coordinate. No backward call.
    delta = 1e-6
    eye = torch.eye(8, dtype=torch.double)
    v = torch.cat((eye[:1] * 0, delta * eye, -delta * eye))[:, :, None]
    m = cell(v).squeeze(-1)
    J = (m[1:9] - m[9:]).T / (2 * delta)
    if J.triu(1).count_nonzero() or J.diag().abs().min() < 1e-2:
        raise ArithmeticError("unobservable operating point")
    return m[0][None, :, None], J


class Program(nn.Module):
    def __init__(self, cell, base, J, G, H, bias, eps, seed):
        super().__init__()
        self.cell = cell
        self.register_buffer("rest", base.clone())
        d, width = G.shape
        rng = torch.Generator().manual_seed(seed)

        def rotation():
            return torch.linalg.qr(torch.randn(width, width, dtype=G.dtype, generator=rng)).Q

        U, V = rotation(), rotation()
        T = J @ J
        W = (U @ V).T @ H
        K = torch.linalg.solve_triangular(T.T, W.flatten(1), upper=True) / eps
        self.first = nn.Linear(d, width, bias=False, dtype=G.dtype)
        self.second = nn.Linear(width, width, bias=False, dtype=G.dtype)
        self.head = nn.Linear(8 * width, H.size(-1), dtype=G.dtype)
        self.first.weight.copy_((eps * G @ U).T)
        self.second.weight.copy_(V.T)
        self.head.weight.copy_(K.reshape(8 * width, -1).T)
        self.head.bias.copy_(bias)

    def encode(self, x, clamp=False):
        a = self.cell(self.first(x)) - self.rest
        z = self.cell(self.second(torch.zeros_like(a) if clamp else a)) - self.rest
        return z.flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


def stats(value, y):
    if not value.isfinite().all():
        raise ArithmeticError("score")
    p = value.argmax(1)
    hit = p == y
    if len(y) == 528:
        # Test and transfer blocks alternate by actor in the decode manifest.
        groups = [g for g, *_ in assignments() if g != "train"]

        def count(name):
            return int(hit[torch.tensor([g == name for g in groups])].sum())

        return dict(
            valid=count("valid"),
            test=count("test"),
            transfer=count("transfer"),
            pred=digest(p),
        )
    return dict(test=int(hit.sum()), pred=digest(p))


@torch.no_grad()
def run(task, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, y, e, z, key = panel(task)
    x, e = x.double(), e.double()
    start = time.process_time()
    cell = Innovations("dual", 8)
    rest, J = response(cell)
    lookup = time.process_time() - start
    start = time.process_time()
    w, b = teacher(x, y)
    G, H, bias, loss = compress(x, w, b, 24)
    preparation = time.process_time() - start
    raw = e.flatten(1) @ w.flatten(0, 1) + b
    compressed = (e @ G).flatten(1) @ H.flatten(0, 1) + bias
    log = dict(
        task=task,
        seed=seed,
        source=key,
        sizes=[len(y), len(z)],
        teacher=stats(raw, z),
        rank24=stats(compressed, z),
        projection=loss,
        diagonal=J.diag().tolist(),
        condition=float(torch.linalg.cond(J @ J)),
        setup_cpu=lookup,
        teacher_cpu=preparation,
        arms=[],
    )
    for eps in (0.25, 0.025, 0.0025, 0.00025):
        start = time.process_time()
        net = Program(cell, rest, J, G, H, bias, eps, seed)
        cpu = time.process_time() - start
        out = torch.cat([net(v) for v in e.split(256)])
        err = float(abs(out - compressed).max())
        margins = compressed.topk(2, 1).values
        stable = (margins[:, 0] - margins[:, 1]) > 2 * err
        if ((out.argmax(1) != compressed.argmax(1)) & stable).any():
            raise ArithmeticError("margin")
        if net.encode(e[:16], clamp=True).std(0).max() != 0:
            raise ArithmeticError("bypass")
        row = dict(
            eps=eps,
            score=stats(out, z),
            max_error=err,
            stable=int(stable.sum()),
            changed=int((out.argmax(1) != compressed.argmax(1)).sum()),
            cpu_write=preparation + cpu,
            head_norm=float(net.head.weight.norm()),
        )
        if eps in (0.25, 0.025):
            start = time.process_time()
            a = torch.cat([net.encode(v) for v in x.split(256)])
            scale = a.std(0, correction=0).clamp_min(1e-4)
            beta, offset = solve(a / scale, one_hot(y).double(), 0.02)
            row["cpu_refit"] = preparation + cpu + time.process_time() - start
            fitted = torch.cat([net.encode(v) for v in e.split(256)]) / scale @ beta + offset
            row["refit"] = stats(fitted, z)
        # Rebuild to avoid changing the shared FP64 field bank across epsilon values.
        fp = Program(Innovations("dual", 8), rest, J, G, H, bias, eps, seed).float()
        single = torch.cat([fp(v.float()) for v in e.split(256)])
        row.update(
            single=stats(single, z),
            max_single=float(abs(single - out).max()),
            single_changed=int((single.argmax(1) != out.argmax(1)).sum()),
        )
        log["arms"].append(row)
    return log


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=["digits", "pen", "speech", "har", "fusion"])
    p.add_argument("seed", type=int, choices=SEEDS)
    args = p.parse_args()
    print(json.dumps(run(args.task, args.seed), allow_nan=False))
