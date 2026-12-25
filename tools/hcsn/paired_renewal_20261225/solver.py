"""Local inversion by segment location followed by safeguarded cubic solves."""

import json
import random
import time

import torch

from bench import SEEDS
from local_edit import generate, rms, wire
from paired import CURVE, CENTER, SCALE, decode, invert_speed, speed


def cubic(v, table):
    if not ((v > 0) & (v < 1)).all() or table.dtype != torch.float64:
        raise ValueError("open branch in double precision required")
    curve = table[:, 4:] - table[:, :4]
    t = v.sqrt()
    # The difference P-A is decreasing; 0 lies before the last knot.
    ix = torch.searchsorted(-curve[:, 0].contiguous(), -t, right=True) - 1
    a, b, c, d = curve[ix].unbind(-1)
    f = ((t - a) / (b + c + d)).clamp(0.0, 1.0)
    lo, hi = torch.zeros_like(v), torch.ones_like(v)
    for _ in range(5):
        g = (a - t) + f * (b + f * (c + f * d))
        deriv = b + f * (2 * c + 3 * d * f)
        lo, hi = torch.where(g > 0, f, lo), torch.where(g < 0, f, hi)
        nxt = f - g / deriv
        f = torch.where(
            (nxt >= lo) & (nxt <= hi) & torch.isfinite(nxt), nxt, 0.5 * (lo + hi)
        )
    result = (CENTER - (ix + f) / 200) / SCALE
    # Near the maximum the derivative vanishes; use the slower bracket for that tail.
    bad = (
        (v > 0.999)
        | ((speed(result, table) - v).abs() > 2e-14)
        | ~torch.isfinite(result)
    )
    if bad.any():
        result[bad] = invert_speed(v[bad], table)
    return result, int(bad.sum())


def trial(inputs, table, method, budget=60):
    x, test, w0, anchors, target, saturated, obs = inputs
    start = time.perf_counter()
    _, _, vh = torch.linalg.svd(anchors, full_matrices=True)
    basis = vh[12:].T
    k = x @ basis
    a, s, bt = torch.linalg.svd(k.flatten(0, 1), full_matrices=False)
    base = x @ w0
    v = decode(obs)
    times = []
    count = 0
    fallback = 0

    def restore(z):
        return w0 + basis @ (bt.T @ (z / s[:, None]))

    def score(z):
        with torch.no_grad():
            w = restore(z)
            error = rms(wire(x @ w, table) - obs)
            preserve = float((anchors @ (w - w0)).abs().max())
            if not (preserve < 1e-10 and torch.isfinite(w).all()):
                raise ArithmeticError("anchor residual")
            times.append([error, time.perf_counter() - start])
            return w

    if method == "cubic":
        u, fallback = cubic(v, table)
        w = score(a.T @ (u - base).flatten(0, 1))
    else:
        z = torch.zeros((52, 24), requires_grad=True)
        opt = torch.optim.LBFGS(
            [z],
            max_iter=1,
            history_size=12,
            line_search_fn="strong_wolfe",
            tolerance_grad=1e-12,
            tolerance_change=1e-16,
        )

        def closure():
            nonlocal count
            count += 1
            opt.zero_grad(set_to_none=True)
            pred = base + (a @ z).view_as(base)
            delta = (
                speed(pred, table) - v if method == "dc_bp" else wire(pred, table) - obs
            )
            loss = delta.square().sum()
            loss.backward()
            return loss

        for _ in range(budget):
            opt.step(closure)
            w = score(z)
            if times[-1][0] <= 0.001:
                break
    elapsed = time.perf_counter() - start
    return dict(
        method=method,
        steps=len(times),
        nfun=count,
        seconds=elapsed,
        hit=times[-1][0] <= 0.001,
        final=times[-1][0],
        transfer=rms(wire(test @ w, table) - wire(test @ target, table)),
        fallback=fallback,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    table = torch.tensor(CURVE["pieces"])
    v = torch.cat(
        [
            torch.linspace(1e-6, 1 - 1e-6, 5001),
            torch.logspace(-15, -3, 30),
            1 - torch.logspace(-15, -3, 30),
        ]
    )
    u, n = cubic(v, table)
    err = float((speed(u, table) - v).abs().max())
    if err > 3e-14:
        raise ValueError(err)
    methods = ["cubic", "dc_bp", "full_bp"]
    for method in methods:
        trial(generate(53, 1, False, table), table, method, 3)
    rng = random.Random(1719)
    cases = [(seed, c, n) for seed in SEEDS for c in (1, 1000) for n in (False, True)]
    rng.shuffle(cases)
    records = []
    for seed, c, noisy in cases:
        sample = generate(seed, c, noisy, table)
        rng.shuffle(methods)
        for method in methods:
            records.append(
                dict(
                    seed=seed, condition=c, noisy=noisy, **trial(sample, table, method)
                )
            )
    print(
        json.dumps(
            dict(points=len(v), fallback=n, speed_error=err, records=records),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
