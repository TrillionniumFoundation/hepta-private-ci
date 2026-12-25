"""Recover continuous drive and its shared weights from a one-scalar margin message."""

import math
import json
import numpy as np
from scipy.optimize import brentq
import torch
from cell import K, B, BIAS, GAIN, A, U, W, flow


def evaluate(x, b, a):
    y = np.maximum(x, 0.0)
    z = np.exp(-y)
    c = 1 + (-K * z / 4 + A * z**3 + (U + W * y) * z**4) / B
    p = (1 + 3 * y) * z**3
    f = np.where(
        x >= 0.0, (0.625 + 0.5 * y) * z**2, 1 - 0.375 * np.exp(2 * np.minimum(x, 0.0))
    )
    return (
        0.25 * b + 0.75 * (3 * c + 9 * p + 4 * a * f) / 16,
        0.5 + 0.5 * a - a * f,
        a * f,
    )


def emit(drives):
    b, _, events = flow(drives)
    before = torch.cat([torch.full_like(b[:1], 0.5), b[:-1]])
    x = BIAS - drives - GAIN * before
    return b - x, b, events


def decode(messages):
    b = a = 0.5
    drives = []
    for z in messages:
        lo, hi = -z, 1.0 - z
        for _ in range(49):
            mid = (lo + hi) * 0.5
            above = (evaluate(mid, b, a)[0] - mid) > z
            lo, hi = np.where(above, mid, lo), np.where(above, hi, mid)
        x = (lo + hi) * 0.5
        drives.append(BIAS - GAIN * b - x)
        b, a, _ = evaluate(x, b, a)
    return np.stack(drives)


def test():
    def boundary(x):
        return evaluate(x, 0.5, 0.5)[0]

    x0 = 1.5
    x1 = brentq(lambda x: boundary(x) - boundary(x0), 2, 4, xtol=5.0e-15)
    row = [evaluate(x, 0.5, 0.5) for x in [x0, x1]]
    assert abs(row[0][0] - row[1][0]) < 1.0e-14 and abs(row[0][2] - row[1][2]) > 0.01
    d = 1 - 9 * K / (256 * B)
    mx = 1.25 / (d - 0.25 - 0.75 * 0.1875 / 0.5)
    bound = (1 + GAIN) * mx + GAIN
    rng = np.random.default_rng(412)
    measurements = []
    for n in [1, 8, 64, 512]:
        X = rng.normal(size=(n, 64, 14))
        X[:, :, -1] = 1
        W0 = rng.normal(size=(14, 6)) * 0.55
        u = X @ W0
        z = emit(torch.from_numpy(u))[0].numpy()
        eps = 1.0e-5
        noise = rng.uniform(-eps, eps, size=z.shape)
        exact = decode(z)
        perturbed = decode(z + noise)
        xx = X.reshape(-1, 14)
        weights = np.linalg.lstsq(xx, exact.reshape(-1, 6), rcond=None)[0]
        noisy = np.linalg.lstsq(xx, perturbed.reshape(-1, 6), rcond=None)[0]
        smin = np.linalg.svd(xx, compute_uv=False)[-1]
        upper = math.sqrt(u.size) * bound * eps / smin
        error = np.max(abs(u - exact))
        factor = np.max(abs(perturbed - u)) / eps
        assert error < 1.0e-12 and factor <= bound + 1.0e-8
        assert (
            np.linalg.norm(W0 - weights) < 1.0e-12
            and np.linalg.norm(W0 - noisy) <= upper
        )
        measurements.append(
            dict(
                length=n,
                drive_error=float(error),
                amplification=float(factor),
                weight_error=float(np.linalg.norm(W0 - weights)),
                noisy_weight_error=float(np.linalg.norm(W0 - noisy)),
                noisy_weight_upper=float(upper),
            )
        )
    x = torch.randn(
        9,
        4,
        2,
        generator=torch.Generator().manual_seed(183),
        dtype=torch.double,
        requires_grad=True,
    )
    assert torch.autograd.gradcheck(lambda v: emit(v)[0], (x,))
    # Each missing feature direction gives arbitrarily many observationally equivalent weights.
    xx = xx.copy()
    xx[:, 1] = xx[:, 0]
    other = W0.copy()
    other[0] += 1.0
    other[1] -= 1.0
    assert abs(xx @ W0 - xx @ other).max() < 1.0e-12
    return dict(
        collision=dict(x=[x0, x1], boundary_ready_and_events=[list(v) for v in row]),
        inverse_bound=bound,
        tests=measurements,
        gradcheck=True,
        deficient_rank=int(np.linalg.matrix_rank(xx)),
    )


if __name__ == "__main__":
    print(json.dumps(test(), indent=2, allow_nan=False))
