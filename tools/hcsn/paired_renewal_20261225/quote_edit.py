"""Recover a reachable fixed-coupon target from optimal boundaries alone."""

import json

import torch

from paired import CENTER, SCALE, propagate
from quotes import Q0, DQ, B0, boundary, fields, recover, step_block


def verify(actual, expected, what, tol):
    if not torch.isfinite(actual).all() or (
        actual.numel() and (actual - expected).abs().max() > tol
    ):
        raise ValueError(what)


@torch.no_grad()
def invert(values, tol=1e-9):
    if (
        values.dtype != torch.float64
        or values.ndim != 3
        or values.size(2) % 2
        or not values.numel()
    ):
        raise ValueError("expected B,T,2H float64")
    v = recover(values)
    if not ((v > 1e-8) & (v < 1 - 1e-8)).all():
        raise ValueError("speed on or near plateau")
    y, _ = propagate(v)
    verify(boundary(Q0 + DQ * y), values, "phase contrast", tol)
    m = sum(y.chunk(2, -1)) / 2
    previous = torch.cat([torch.zeros_like(m[:, :1]), m[:, :-1]], 1)
    q = Q0 + DQ * previous
    b = boundary(q)
    lo, hi = torch.zeros_like(v), torch.full_like(v, 0.5)
    for _ in range(46):
        mid = (lo + hi) / 2
        a, p, _ = fields(q, mid, b)
        left = p - a > v.sqrt()
        lo, hi = torch.where(left, mid, lo), torch.where(left, hi, mid)
    u = (CENTER + torch.log(B0 / b) - (lo + hi) / 2) / SCALE
    verify(step_block(u)[0], values, "driver replay", tol)
    return u


@torch.no_grad()
def edit(w, k, values, anchors, tol=1e-9):
    if not 0 < tol <= 1e-6 or not all(
        x.dtype == torch.float64 and torch.isfinite(x).all()
        for x in (w, k, values, anchors)
    ):
        raise ValueError("expected finite float64 arrays")
    if (
        w.ndim != 2
        or k.ndim != 3
        or k.size(2) != w.size(0)
        or anchors.ndim != 2
        or anchors.size(1) != w.size(0)
        or values.shape != (*k.shape[:2], 2 * w.size(1))
    ):
        raise ValueError("shape")
    u = invert(values, tol)
    _, s, vh = torch.linalg.svd(
        anchors, full_matrices=anchors.size(0) < anchors.size(1)
    )
    rank = int((s > s[:1] * max(anchors.shape) * torch.finfo(w.dtype).eps).sum())
    n = vh[rank:].T
    keys = k.flatten(0, 1)
    target = u.flatten(0, 1) - keys @ w
    new = w + n @ (torch.linalg.pinv(keys @ n) @ target)
    verify(anchors @ new, anchors @ w, "protected rows", tol)
    verify(k @ new, u, "unreachable update", tol)
    verify(step_block(k @ new)[0], values, "output replay", tol)
    return new


def tests():
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    records = []
    for seed in [113, 227, 349, 461, 577]:
        torch.manual_seed(seed)
        k = torch.randn(3, 8, 36)
        w = 0.02 * torch.randn(36, 4)
        anchors = torch.randn(8, 36)
        target = 0.03 * torch.randn_like(w)
        quotes, _, _ = step_block(k @ target)
        new = edit(w, k, quotes, anchors)
        records.append(
            dict(
                seed=seed,
                error=float((step_block(k @ new)[0] - quotes).abs().max()),
                driver=float((k @ (new - target)).abs().max()),
                anchor=float((anchors @ (new - w)).abs().max()),
            )
        )
    bad = quotes.clone()
    bad[:, 0, 0] += 0.0001
    errors = []
    for value, old in [
        (quotes, torch.eye(36)),
        (bad, anchors),
        (step_block(torch.full_like(k @ w, 5.0))[0], anchors),
        (quotes + 0.2, anchors),
    ]:
        try:
            edit(w, k, value, old)
        except ValueError as e:
            errors.append(str(e))
        else:
            raise AssertionError("invalid update accepted")
    if errors != [
        "unreachable update",
        "phase contrast",
        "speed on or near plateau",
        "outside quote band",
    ]:
        raise AssertionError(errors)
    return dict(records=records, rejected=errors)


if __name__ == "__main__":
    print(json.dumps(tests(), indent=2, allow_nan=False))
