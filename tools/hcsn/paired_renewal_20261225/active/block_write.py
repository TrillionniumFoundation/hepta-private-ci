"""Label-only hidden writes by paired ridge reduction on the actual population traces."""

import math
import time

import torch
import torch.nn.functional as F

from fisher import directions
from paired import invert_speed, speed, kernel, propagate, RHO
from write import set_weights, normalized_solve


def weights(x, y, table, mode, scales, regularizers):
    """Fixed candidate drives, including a class-pair Fisher baseline."""
    lo, hi = invert_speed(x.new_tensor([0.15, 0.85]), table.to(x), mode, 26)
    all_w = []
    for reg in regularizers:
        a, b = directions(x, y, 6, reg)
        for gain in scales:
            amp = gain * (hi - lo) * 0.5
            all_w.append(torch.cat((amp * a, (b * amp + (hi + lo) * 0.5)[None])))
    return torch.cat(all_w, 1)


def trajectories(x, w, table, mode):
    """Return [rows,pairs,2], preserving both wires of every candidate."""
    results = []
    for block in w.split(24, 1):
        values = speed(
            x @ block[:-1] + block[-1], table, "hx" if mode == "restart" else mode
        )
        if mode == "restart":
            ac = (RHO / (2 * math.pi)) * torch.sin(2 * math.pi * values)
            wire = kernel(x.shape[1], x) @ (
                2 * torch.cat([values + ac, values - ac], -1) - 1
            )
        else:
            wire = propagate(values, rho=0 if mode == "flat" else RHO)[0]
        results.append(torch.stack(wire.mean(1).chunk(2, -1), -1))
    return torch.cat(results, 1)


def design(pairs, labels, penalty):
    n = len(pairs)
    raw = pairs.flatten(1).double()
    z = (raw - raw.mean(0)) / raw.std(0, correction=0).clamp_min(1e-4)
    centered = labels.double() - labels.double().mean(0)
    gram = z.T @ z / n + penalty * torch.eye(z.shape[1], device=z.device, dtype=z.dtype)
    cross = z.T @ centered / n
    return gram, cross, (centered.square().sum() / n)


def select(pairs, labels, steps, penalty=0.01, verify=False):
    """Block Schur sweep. Each pivot is an entire neuron, not one chosen wire."""
    if penalty <= 0 or not 0 < steps <= pairs.shape[1]:
        raise ValueError("positive regularizer and attainable number of pairs required")
    g, h, energy = design(pairs, labels, penalty)
    if verify:
        original_g, original_h = g.clone(), h.clone()
    pivots, active, progress = [], [], []
    mask = torch.zeros(pairs.shape[1], dtype=torch.bool, device=g.device)
    errors = []
    for _ in range(steps):
        l, r = g.diagonal().view(-1, 2).unbind(1)
        off = g.diagonal(offset=1)[::2]
        u, v = h[0::2], h[1::2]
        det = l * r - off.square()
        score = (
            r * u.square().sum(1) + l * v.square().sum(1) - 2 * off * (u * v).sum(1)
        ) / det.masked_fill(mask, 1.0)
        j = int(score.masked_fill(mask, -torch.inf).argmax())
        ids = slice(2 * j, 2 * j + 2)
        pivots.append(j)
        active.extend([2 * j, 2 * j + 1])
        mask[j] = True
        reduction = score[j]
        if not torch.isfinite(reduction) or float(reduction) < -1.0e-9:
            raise ArithmeticError("invalid gain")
        cur = g[ids, ids]
        cols = g[:, ids]
        left = torch.linalg.solve(cur, cols.T).T
        h = h - left @ h[ids]
        g = g - left @ cols.T
        energy = energy - reduction
        progress.append(energy.item())
        if verify:
            sub = original_g[active][:, active]
            cross = original_h[active]
            mu = labels.double() - labels.double().mean(0)
            exact = (
                mu.square().sum() / len(mu)
                - (cross * torch.linalg.solve(sub, cross)).sum()
            )
            errors.append(float(abs(energy - exact)))
    if errors and max(errors) > 1e-8:
        raise ArithmeticError(("ridge mismatch", max(errors)))
    return pivots, progress, max(errors) if errors else None


@torch.no_grad()
def train(
    net,
    train,
    valid,
    scales=(0.5, 1.4),
    regs=(0.001, 0.1),
    mode="hx",
    verify=False,
    select_penalty=0.01,
    head_grid=(0.0001, 0.001, 0.01, 0.1),
):
    start = time.perf_counter()
    x, y = train
    val, vy = valid
    labels = F.one_hot(y, 6).to(x)
    report = []
    for layer in net.body:
        t0 = time.perf_counter()
        bank = weights(
            x, y, net.table, "hx" if mode == "restart" else mode, scales, regs
        )
        t1 = time.perf_counter()
        pool = trajectories(x, bank, net.table, mode)
        t2 = time.perf_counter()
        idx, history, err = select(
            pool, labels, layer.out_features, select_penalty, verify
        )
        t3 = time.perf_counter()
        chosen = bank[:, idx]
        set_weights(layer, chosen)
        x, vout = (
            forward_layer(net, layer, x, mode),
            forward_layer(net, layer, val, mode),
        )
        val = vout
        if verify:
            check = torch.stack(x.mean(1).chunk(2, -1), -1)
            torch.testing.assert_close(check, pool[:, idx], rtol=2.0e-4, atol=3.0e-5)
        report.append(
            dict(
                size=bank.size(1),
                idx=idx,
                local=history,
                error=err,
                seconds=[t1 - t0, t2 - t1, t3 - t2, time.perf_counter() - t3],
            )
        )
    features = x.mean(1)
    best = -1
    hits = []
    for lam in head_grid:
        w = normalized_solve(features, labels, lam)
        set_weights(net.head, w)
        n = int((net.head(val.mean(1)).argmax(1) == vy).sum())
        hits.append(n)
        if n > best:
            best, keep = n, w
    set_weights(net.head, keep)
    return dict(
        hits=hits,
        validation=best / len(val),
        layers=report,
        seconds=time.perf_counter() - start,
    )


def forward_layer(net, layer, x, mode):
    if mode == "restart":
        v = speed(layer(x), net.table)
        ac = (RHO / (2 * math.pi)) * torch.sin(2 * math.pi * v)
        return kernel(x.shape[1], x) @ (2 * torch.cat((v + ac, v - ac), -1) - 1)
    if net.mode != mode:
        raise ValueError("activation mismatch")
    return net.layer(layer, x)[0]


@torch.no_grad()
def evaluate(net, x, mode):
    for layer in net.body:
        x = forward_layer(net, layer, x, mode)
    return net.head(x.mean(1))
