"""Finite-volume substochastic transition using the inverse single-frame speed."""

import json
from pathlib import Path
import time

import numpy as np
from scipy.special import ndtr
import torch

from fit_quotes import coefficients, NX, NQ
from paired import CENTER, SCALE
from quotes import Q0, DQ, B0, boundary, velocity
from noise_gpu import SIGMAS, GAINS, CENTER_DRIVE, CHECKPOINTS


def qrate(m, k):
    return Q0 + DQ * torch.tanh(k * m)


def prepare(gains):
    out = []
    for k in gains:
        s = torch.tensor([-1.0, 1.0], dtype=torch.float64)
        m = s * 0
        for _ in range(16):
            m = 0.5 * m + velocity(0.3 * s, qrate(m, k)) - 0.5
        out.append(m.tolist())
    return np.array(out)


def invert_rows(nodes, edges, k, side, coeff):
    """Per-source inverse at each endpoint of a destination cell."""
    pressure = np.tanh(k * side * nodes)
    q = Q0 + DQ * pressure
    qq = (pressure + 1) * (NQ / 2)
    i = np.minimum(qq.astype(int), NQ - 1)
    f = qq - i
    c = coeff[i]
    t = f[:, None, None]
    row = c[:, :, 0] + t * (c[:, :, 1] + t * (c[:, :, 2] + t * c[:, :, 3]))
    v = 0.5 + side * (edges[None, :] - 0.5 * nodes[:, None])
    target = np.sqrt(np.clip(v, 0, 1))
    # The speed is strictly increasing in u between plateaus. Use the crossing
    # of the unsquared excess. This also defines the silent and full thresholds.
    breaks = np.concatenate([row[:, :, 0], row[:, -1:, :].sum(axis=2)], 1)
    if np.any(np.diff(breaks, axis=1) > 1.0e-9):
        raise ArithmeticError("nonmonotone price break")
    j = np.stack(
        [
            np.searchsorted(-r, -s, side="right") - 1
            for r, s in zip(breaks, target, strict=True)
        ]
    )
    j = np.clip(j, 0, NX - 1)
    a, b, c, d = np.moveaxis(row[np.arange(len(nodes))[:, None], j], -1, 0)
    low = np.zeros_like(v)
    high = np.ones_like(v)
    for _ in range(24):
        mid = 0.5 * (low + high)
        forward = a + mid * (b + mid * (c + mid * d)) > target
        low = np.where(forward, mid, low)
        high = np.where(forward, high, mid)
    x = (j + 0.5 * (low + high)) / (2 * NX)
    h = boundary(torch.from_numpy(q)).numpy()
    u = (CENTER + np.log(B0 / h[:, None]) - x) / SCALE
    stride = max(1, len(nodes) // 17)
    ref = velocity(
        torch.tensor(u[::stride, ::stride]), torch.tensor(q[::stride])[:, None]
    ).numpy()
    err = float(np.max(np.abs(ref - target[::stride, ::stride] ** 2)))
    if err > 2.0e-7:
        raise ArithmeticError(("inverse check", err))
    return u, v, err


def kernel(u, v, side, sigma):
    # Endpoints are interior grid nodes, so v never equals exactly 0 or 1 here.
    if ((v == 0) | (v == 1)).any():
        raise ArithmeticError("an endpoint needs the plateau mass convention")
    cdf = ndtr(side * (u - CENTER_DRIVE) / sigma)
    cdf = np.where(v < 0, float(side < 0), np.where(v > 1, float(side > 0), cdf))
    matrix = np.diff(cdf, axis=1)
    if matrix.min() < -1.0e-10 or not np.allclose(
        matrix.sum(1) + cdf[:, 0], 1.0, atol=1e-12, rtol=0
    ):
        raise ValueError("non-stochastic rows")
    return matrix.clip(min=0)


def run():
    torch.set_num_threads(1)
    start = time.perf_counter()
    coeff = coefficients()[1].numpy()
    initial = prepare(GAINS)
    records = []
    for cells in [64, 128, 256, 512]:
        edges = np.arange(cells + 1, dtype=float) / cells
        nodes = (edges[:-1] + edges[1:]) / 2
        for ig, k in enumerate(GAINS):
            for column, side in enumerate([-1, 1]):
                m0 = side * initial[ig, column]
                u, v, err = invert_rows(np.r_[nodes, m0], edges, k, side, coeff)
                for sigma in SIGMAS:
                    full = kernel(u, v, side, sigma)
                    P = full[:-1]
                    mu = full[-1]
                    # Binary powering of P, with the first transition from the
                    # actual prepared pressure. Cache powers for every checkpoint.
                    powers = [P]
                    while 2 ** len(powers) < max(CHECKPOINTS):
                        powers.append(powers[-1] @ powers[-1])
                    exits = []
                    roundoff = 0.0
                    for t in CHECKPOINTS:
                        dist = mu
                        for n, p in enumerate(powers):
                            if (t - 1) >> n & 1:
                                dist = dist @ p
                        raw = float(1 - dist.sum())
                        truncated = min(1.0, max(0.0, raw))
                        roundoff = max(roundoff, abs(truncated - raw))
                        if roundoff > 1e-10:
                            raise ArithmeticError("roundoff")
                        exits.append(truncated)
                    records.append(
                        dict(
                            cells=cells,
                            gain=k,
                            side=side,
                            sigma=sigma,
                            exits=exits,
                            inverse_error=err,
                            roundoff=roundoff,
                        )
                    )
        print(cells, round(time.perf_counter() - start, 3), flush=True)
    return dict(
        initial=initial.tolist(),
        frames=CHECKPOINTS,
        records=records,
        seconds=time.perf_counter() - start,
    )


if __name__ == "__main__":
    Path("first_exit.json").write_text(
        json.dumps(run(), allow_nan=False, separators=(",", ":")) + "\n"
    )
