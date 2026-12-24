"""Isolate readout geometry and parameter count in label-only rolling fits."""

import argparse
import json
from pathlib import Path
from time import process_time as cpu

import numpy as np
import torch
from torch.nn.functional import one_hot

from roll_har import RIDGE, info, output, load
from roll_log import LogEncoder, log_pool
from roll_cross import whole, division, warm
from roll_spatial import arrange
from score_edit import collect, edit

ARMS = ("roll", "tanh", "raw", "ssm", "noqueue", "linearized", "call", "put", "lif")
KERNEL = ARMS[:4]


def scale(x):
    return x.mean(0), x.std(0, correction=0).clamp_min(1e-4)


def factors(x, y, classes, weight=None):
    Y = one_hot(y, classes).double()
    if weight is None:
        weight = x.new_ones(len(x))
    weight = weight / weight.sum()
    p = weight @ Y
    if not p.min() > 0:
        raise ValueError("missing training class")
    m = ((Y.T * weight) @ x) / p[:, None]
    a = x - Y @ m
    return p, m, (a.T * weight) @ a


def solve(stat, r, normalize=False):
    p, m, U = stat
    w = torch.linalg.solve(U + r * torch.eye(len(U), dtype=U.dtype), m.T)
    b = p.log() - 0.5 * (m * w.T).sum(1)
    if normalize:
        w = w - w.mean(1, keepdim=True)
        b = b - b.mean()
        gap = p @ ((w.T * m).sum(1) + b)
        if gap <= 0:
            raise ArithmeticError("nonpositive class contrast")
        w, b = w / gap, b / gap
    return w, b


def affine(x, y, people):
    Y = one_hot(y, 6).double()
    p = Y.mean(0)
    xx = x.T @ x / len(x)
    xy = x.T @ (Y - p) / len(x)
    # Within each class, all represented subjects receive the same total mass.
    g = torch.as_tensor(people, dtype=torch.long)
    count = torch.bincount(g * 6 + y, minlength=31 * 6).reshape(31, 6)
    q = 1.0 / (count[g, y].double() * (count > 0).sum(0)[y].double())
    full = factors(x, y, 6)
    balanced = factors(x, y, 6, q)
    group = factors(x, y // 3, 2)
    local = [factors(x[y // 3 == j], y[y // 3 == j] % 3, 3) for j in range(2)]
    peak = 0.0
    candidates = {key: [] for key in ("ridge", "lda", "balanced", "groups")}
    for r in RIDGE:
        w = torch.linalg.solve(xx + r * torch.eye(len(xx), dtype=x.dtype), xy)
        candidates["ridge"].append((r, 0, w, p))
        u, v = solve(full, r)
        update = edit(collect(x @ w + p, y))
        a, b = update.fold(w.T, p)
        peak = max(peak, float((a.T - u).abs().max()), float((b - v).abs().max()))
        candidates["lda"].append((r, 0, u, v))
        candidates["balanced"].append((r, 0, *solve(balanced, r)))
        gw, gb = solve(group, r, True)
        cw, cb = zip(*(solve(part, r, True) for part in local))
        for coeff in (0.5, 1.0, 2.0, 4.0):
            grouped_w = torch.cat(cw, 1) + coeff * gw.repeat_interleave(3, 1)
            grouped_b = torch.cat(cb) + coeff * gb.repeat_interleave(3)
            candidates["groups"].append((r, coeff, grouped_w, grouped_b))
    if peak >= 1e-7:
        raise ArithmeticError(peak)
    return candidates, peak


def linear(x, y, g, v, z, t, u):
    start = cpu()
    mu, sd = scale(x)
    collection, peak = affine((x - mu) / sd, y, g)
    winners = {}
    for kind, options in collection.items():
        validation = []
        for r, c, w, b in options:
            a = w / sd[:, None]
            offset = b - mu @ a
            right = int(((v @ a + offset).argmax(1) == z).sum())
            validation.append((right, r, c, a.float(), offset.float()))
        n, r, c, w, b = max(validation, key=lambda row: row[0])
        winners[kind] = (
            dict(
                selected=n,
                penalty=r,
                multiplier=c,
                validation=int(((v.float() @ w + b).argmax(1) == z).sum()),
                choices=[row[0] for row in validation],
            ),
            w,
            b,
        )
    elapsed = cpu() - start
    winner = max(winners, key=lambda k: winners[k][0]["selected"])
    output = {}
    for name, (row, w, b) in winners.items():
        output[name] = dict(**row, **info(t.float() @ w + b, u))
    return dict(time=elapsed, identity=peak, choose=winner, linear=output)


def distance(a, b):
    return (a.square().sum(1)[:, None] + b.square().sum(1) - 2 * a @ b.T).clamp_min_(0)


def kernel(x, y, v, z, t, u, *, return_scores=False):
    start = cpu()
    mu, sd = scale(x)
    sd = sd * ((x - mu) / sd).square().sum(1).mean().sqrt()
    x = (x - mu) / sd
    order = torch.randperm(len(x), generator=torch.Generator().manual_seed(71347))[:1024]
    centers = x[order]
    d = distance(x, centers)
    vd = distance((v - mu) / sd, centers)
    labels = one_hot(y, 6).double()
    m = labels.mean(0)
    choices = []
    for coefficient in (0.25, 1.0, 4.0):
        k = torch.exp(-coefficient * d)
        l = torch.exp(-coefficient * vd)
        cross = k.T @ (labels - m)
        cov = k.T @ k
        for penalty in (0.01, 0.1, 1.0):
            a = cov + penalty * k[order]
            a.diagonal().add_(1e-5)
            weight = torch.cholesky_solve(cross, torch.linalg.cholesky(a))
            correct = int(((l @ weight + m).argmax(1) == z).sum())
            choices.append((correct, coefficient, penalty, weight))
    n, c, r, w = max(choices, key=lambda rec: rec[0])
    elapsed = cpu() - start
    out = torch.exp(-c * distance((t - mu) / sd, centers)) @ w + m
    if return_scores:
        return torch.exp(-c * vd) @ w + m, out
    return dict(
        validation=n,
        choices=[a[0] for a in choices],
        penalty=r,
        coefficient=c,
        time=elapsed,
        storage=int(centers.numel() + sd.numel() + mu.numel() + w.numel() + m.numel()),
        **info(out, u),
    )


@torch.no_grad()
def run(data, people, arm):
    (x, y), (v, z), (t, u) = data
    begin = cpu()
    if arm == "raw":
        f = log_pool(x)
        gather = log_pool
    else:
        net = LogEncoder(arm)
        h, _, _ = arrange(net, x, y, 1)
        f = log_pool(h)
        del h
        gather = lambda r: output(net, r, features=True)
    valid = gather(v)
    feature_time = cpu() - begin
    test = gather(t)
    f, valid, test = f.double(), valid.double(), test.double()
    result = linear(f, y, people, valid, z, test, u)
    result["feature_time"] = feature_time
    if arm in KERNEL:
        result["kernel"] = kernel(f, y, valid, z, test, u)
    return result


def task(k, corpus):
    _, _, people, key = corpus
    if k == 10:
        a, b, c, _ = load()
        data = a, b, c
        g = people[:7352]
        g = g[~np.isin(g, [1, 3, 5])]
    else:
        data, meta = division(corpus, k)
        g = people[~np.isin(people, meta["test"] + meta["validation"])]
    assert len(g) == len(data[0][0])
    rows = {}
    for arm in ARMS:
        a = run(data, g, arm)
        rows[arm] = a
        if arm != "raw":
            if k == 10:
                prior = json.loads(Path(f"roll_spatial_{arm}_1_log.json").read_text())
            else:
                prior = json.loads(Path(f"roll_cross_{k}.json").read_text())["rows"]["write_" + arm]
            assert prior["guesses"] == a["linear"]["ridge"]["guesses"]
        print(
            k,
            arm,
            a["choose"],
            [h["right"] for h in a["linear"].values()],
            a.get("kernel", {}).get("right"),
            flush=True,
        )
    return dict(fold=k, source=key, rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("fold", nargs="+", type=int, choices=range(11))
    args = p.parse_args()
    warm()
    corpus = whole()
    for k in args.fold:
        Path(f"roll_heads_{k}.json").write_text(json.dumps(task(k, corpus), allow_nan=False) + "\n")
