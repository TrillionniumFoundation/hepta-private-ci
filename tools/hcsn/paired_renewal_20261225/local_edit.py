"""Trajectory-supervised local writing. The classifier experiments use no such labels."""

import json
import math
import random
import time

import torch

from bench import SEEDS
from paired import CURVE, decode, invert_speed, propagate, speed


def wire(x, table):
    return propagate(speed(x, table))[0]


def rms(x):
    return float(x.square().mean().sqrt().detach())


def generate(seed, cond, noisy, table):
    rng = torch.Generator().manual_seed(seed)

    def sample(*args):
        return torch.randn(*args, generator=rng)

    basis = torch.linalg.qr(sample(64, 64))[0]
    anchor = basis[:, :12].T
    free = basis[:, 12:]
    design = 16 * torch.linalg.qr(sample(256, 52))[0]
    scaling = torch.logspace(0, -math.log10(cond), 52)
    x = ((design * scaling) @ free.T + sample(256, 12) @ anchor).reshape(32, 8, 64)
    test = sample(32, 8, 64)
    w0 = 0.006 * sample(64, 24)
    delta = free @ (0.032 * sample(52, 24))
    if (x @ (w0 + delta)).abs().max() > 1.0:
        delta *= (0.9 - (x @ w0).abs().max()) / (x @ delta).abs().max()
    wstar = w0 + delta
    v = speed(x @ wstar, table)
    saturated = int(((v == 0) | (v == 1)).sum())
    clean = wire(x @ wstar, table)
    observed = (clean * 1024).round() / 1024 if noisy else clean
    return x, test, w0, anchor, wstar, saturated, observed


def trial(inputs, table, method, iters=60):
    x, test, w0, anchors, target, saturated, obs = inputs
    start = time.perf_counter()
    _, _, vh = torch.linalg.svd(anchors, full_matrices=True)
    N = vh[12:].T
    X = x @ N
    base = x @ w0
    times = []

    def score(update):
        with torch.no_grad():
            error = rms(wire(base + X @ update, table) - obs)
            times.append([error, time.perf_counter() - start])

    nfun = 0
    if method == "lbfgs":
        u = torch.zeros((52, 24), requires_grad=True)
        opt = torch.optim.LBFGS(
            [u],
            lr=1.0,
            line_search_fn="strong_wolfe",
            max_iter=1,
            history_size=12,
            tolerance_grad=1e-12,
            tolerance_change=1e-16,
        )

        def closure():
            nonlocal nfun
            nfun += 1
            opt.zero_grad(set_to_none=True)
            loss = (wire(base + X @ u, table) - obs).square().sum()
            loss.backward()
            return loss

        for _ in range(iters):
            old = nfun
            opt.step(closure)
            score(u)
            if nfun == old + 1 and times[-1][0] < 1e-10:
                break
        u = u.detach()
    else:
        v = decode(obs)
        rhs = (invert_speed(v, table) - base).flatten(0, 1)
        a, s, bt = torch.linalg.svd(X.flatten(0, 1), full_matrices=False)
        reg = 1e-4 * s[0] ** 2 if method == "ridge" else 0.0
        u = bt.T @ ((s / (s * s + reg))[:, None] * (a.T @ rhs))
        score(u)
    W = w0 + N @ u
    preserve = float((anchors @ (W - w0)).abs().max())
    elapsed = time.perf_counter() - start
    if preserve > 1e-10 or not torch.isfinite(W).all():
        raise ValueError("anchor drift or nonfinite model")
    # Checkpoint times include the observed RMS. Final anchor verification is in elapsed.
    first = next((t for err, t in times if err <= 0.001), None)
    return dict(
        method=method,
        steps=len(times),
        nfun=nfun,
        final=times[-1][0],
        elapsed=elapsed,
        first=first,
        anchor=preserve,
        weight_relative=float(
            torch.linalg.norm(W - target) / torch.linalg.norm(target - w0)
        ),
        clean_new_rms=rms(wire(test @ W, table) - wire(test @ target, table)),
        saturated=saturated,
        curve=times,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    table = torch.tensor(CURVE["pieces"])
    methods = ["inverse", "ridge", "lbfgs"]
    for method in methods:
        trial(generate(53, 1, False, table), table, method, iters=3)
    cases = [(seed, c, n) for seed in SEEDS for c in (1, 1000) for n in (False, True)]
    rng = random.Random(5462)
    rng.shuffle(cases)
    records = []
    for seed, c, n in cases:
        inp = generate(seed, c, n, table)
        rng.shuffle(methods)
        for method in methods:
            records.append(
                dict(seed=seed, condition=c, noisy=n, **trial(inp, table, method))
            )
    print(json.dumps(records, allow_nan=False, separators=(",", ":")))
