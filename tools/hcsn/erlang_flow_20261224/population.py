"""Discrete first-passage trials, finite populations and the exact finite-N gradient."""

import json
import math
import numpy as np
from scipy.stats import binom
import torch

from cell import BIAS, GAIN, advance, channels, flow


def hitting(rng):
    n = 250_000
    points = []
    for x in (-1.0, -0.2, 0.0, 0.4, 0.9, 1.5, 2.5):
        # At diffusivity one, tau_y has law y²/(2 G²) for standard normal G.
        margin = np.maximum(0, x + rng.exponential(0.5, n))
        life = rng.gamma(2, 0.25, n)
        events = margin**2 <= 2 * rng.normal(size=n) ** 2 * life
        p = channels(torch.tensor(x, dtype=torch.double))[2].item()
        z = (events.mean() - p) / math.sqrt(p * (1 - p) / n)
        assert abs(z) < 5.0
        points.append(
            dict(margin=x, observed=float(events.mean()), expected=p, z=float(z))
        )
    return points


def batches(rng):
    t = np.arange(256)
    u = 0.3 + 0.6 * np.sin(0.21 * t) + 0.23 * np.cos(0.05 * t)
    ref, state, j = flow(torch.from_numpy(u))
    rows = []
    paths = 512
    for n in (16, 64, 256, 1024, 4096):
        b = torch.full((paths,), 0.5, dtype=torch.double)
        available = np.full(paths, n // 2)
        a0 = b0 = torch.tensor(0.5, dtype=torch.double)
        squared = np.zeros(3)
        worst = 0.0
        for i, v in enumerate(u):
            c, p, f = channels(BIAS - v - GAIN * b)
            hit = rng.binomial(available, f.numpy())
            release = rng.binomial(n - available, 0.5)
            available += release - hit
            a = available / n
            b = 0.25 * b + 0.75 * (3 * c + 9 * p + 4 * torch.from_numpy(hit / n)) / 16
            b0, a0, j0 = advance(b0, a0, v)
            d = np.stack(
                (b.numpy() - ref[i].item(), a - a0.item(), hit / n - j[i].item())
            )
            squared += (d * d).mean(axis=1)
            worst = max(worst, float(np.max(abs(d[:2]))))
        upper = math.sqrt(math.log(4 * len(t) * paths / 0.05) / (2 * n)) / (1 - 0.7625)
        assert worst < upper
        rows.append(
            dict(
                n=n,
                rms=np.sqrt(squared / len(t)).tolist(),
                max_state=worst,
                upper95=upper,
            )
        )
    assert all(0.4 < rows[i + 1]["rms"][0] / rows[i]["rms"][0] < 0.6 for i in range(4))
    return rows


def two_frames(n, drive):
    # Enumerate the first transition, then use the conditional expected terminal boundary.
    half = n // 2
    b = a = torch.tensor(0.5, dtype=torch.double)
    c, p, f = channels(BIAS - drive[0] - GAIN * b)
    i = torch.arange(half + 1, dtype=torch.double)
    logw = torch.tensor(binom.logpmf(i.numpy(), half, 0.5))
    logp = logw + half * math.log(2) + i * f.log() + (half - i) * (-f).log1p()
    mass = torch.exp(logp[:, None] + logw[None, :])
    bb = 0.25 * b + 0.75 * (3 * c + 9 * p + 4 * i / n) / 16
    aa = (half - i[:, None] + i[None, :]) / n
    expectation = advance(bb[:, None], aa, drive[1])[0]
    return (mass * expectation).sum()


def expected_gradient():
    x = torch.tensor([0.42, 0.36], dtype=torch.double, requires_grad=True)
    y = flow(x)[0][-1]
    grad = torch.autograd.grad(y, x)[0]
    results = []
    for n in [2, 8, 32, 128, 512]:
        result = two_frames(n, x)
        g = torch.autograd.grad(result, x)[0]
        c = x.detach()
        errors = []
        for j, v in enumerate(1.0e-5 * torch.eye(2, dtype=torch.double)):
            dx = (two_frames(n, c + v) - two_frames(n, c - v)) / 2.0e-5
            errors.append(abs(float(g[j] - dx)))
        assert max(errors) < 1.0e-8
        results.append(
            dict(
                n=n,
                mean_error=abs(float((result - y).detach())),
                gradient_error=float((grad - g).abs().max()),
                fd_error=max(errors),
            )
        )
    assert results[0]["gradient_error"] > 100 * results[-1]["gradient_error"]
    return dict(limit=float(y.detach()), gradient=grad.tolist(), counts=results)


if __name__ == "__main__":
    torch.set_num_threads(1)
    rng = np.random.default_rng(891)
    print(
        json.dumps(
            dict(
                hitting=hitting(rng), population=batches(rng), exact=expected_gradient()
            ),
            indent=2,
            allow_nan=False,
        )
    )
