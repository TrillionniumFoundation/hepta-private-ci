"""Weak derivatives via one tagged Bernoulli and analytic integration of the final hit."""

from pathlib import Path
from time import perf_counter
import math
import json
import torch

GAIN, BIAS, C = 0.35, 0.825, 3 / 16
B, K, J = 1237 / 3150, 185 / 81, 2 * (29 / 81 - 19 / 63)
W = 3 * J / 5
U = (J + 6 * W) / 5
A = K / 4 - B - U
T = (2, 8, 32, 128, 512, 2048)
SIZES = (4, 16, 64, 256, 1024, 4096)
MARGINS = (0.0, 0.28)
SEED = 278013
SAMPLES = 131072


def fields(x):
    y = x.clamp_min(0.0)
    z = (-y).exp()
    p = (1 + 3 * y) * z**3
    cp = (z * (K / 4 - 3 * A * z**2 - (4 * U - W + 4 * W * y) * z**3)) / B
    equity = 1 + z * (-K / 4 + A * z**2 + (U + W * y) * z**3) / B
    charge = (9 * equity + 27 * p) / 64
    h = torch.exp(2 * x.clamp_max(0.0))
    f = torch.where(x >= 0.0, (0.625 + 0.5 * y) * z**2, 1.0 - 0.375 * h)
    if torch.is_grad_enabled() or x.requires_grad:
        raise RuntimeError("use explicit derivatives under no_grad")
    fx = torch.where(x >= 0.0, -(0.75 + y) * z**2, -0.75 * h)
    sx = (9 * cp - 243 * y * z**3) / 64
    return charge, f, sx, fx


def drive(t):
    return 0.65 if t == 0 else 0.3 + 0.6 * math.sin(0.21 * t) + 0.23 * math.cos(0.05 * t)


def last(b, a, u):
    s, f, sx, fx = fields(BIAS - u - GAIN * b)
    value = 0.25 * b + s + C * a * f
    du = -sx - C * a * fx
    return value, 0.25 + GAIN * du, C * f, du


@torch.no_grad()
def references(times=T):
    b = a = torch.tensor(0.5, dtype=torch.float64)
    out = []
    for k in range(max(times) - 1):
        u = drive(k)
        s, f, sx, fx = fields(BIAS - u - GAIN * b)
        bn = 0.25 * b + s + C * a * f
        an = 0.5 + 0.5 * a - a * f
        if k + 2 in times:
            for m in MARGINS:
                final = BIAS - GAIN * float(bn) - m
                value, db, da, du = last(bn, an, final)
                pen = db * (-sx - C * a * fx) + da * a * fx
                out.append((k + 2, m, final, [float(value), float(pen), float(du)]))
        b, a = bn, an
    return out


def tagged(b, r, n, u, final, common, release):
    # common is the crowd's hit count after excluding one ready cell, if available.
    a = r / n
    s, f, sx, fx = fields(BIAS - u - GAIN * b)
    usable = r > 0
    p = torch.where(usable, f, 0.0)
    b0 = 0.25 * b + s + C * common / n
    a0 = (r - common + release) / n
    step = usable.to(b.dtype) / n
    y0, db0, _, g0 = last(b0, a0, final)
    y1, db1, _, g1 = last(b0 + C * step, a0 - step, final)
    val = y0 + p * (y1 - y0)
    pen = -sx * (db0 + p * (db1 - db0)) - a * fx * n * (y1 - y0)
    lastgrad = g0 + p * (g1 - g0)
    return torch.stack((val, pen, lastgrad), -1)


def sync(device):
    if str(device).startswith("cuda"):
        torch.cuda.synchronize()
    return perf_counter()


@torch.no_grad()
def run(device="cuda", samples=SAMPLES, times=T, sizes=SIZES):
    torch.manual_seed(SEED)
    refs = references(times)
    n = torch.tensor(sizes, dtype=torch.float64, device=device).reshape(-1, 1).expand(-1, samples)
    half = torch.full_like(n, 0.5)
    b = half
    r = n / 2
    rows = []
    count = 0
    start = sync(device)
    for k in range(max(times) - 1):
        u = drive(k)
        s, f, _, _ = fields(BIAS - u - GAIN * b)
        release = torch.binomial(n - r, half)
        if k + 2 in times:
            h = torch.binomial((r - 1).clamp_min(0.0), f)
            for t, m, v, ref in refs:
                if t != k + 2:
                    continue
                z = tagged(b, r, n, u, v, h, release)
                var, mean = torch.var_mean(z, 1)
                se = (var / samples).sqrt()
                stats = torch.stack((mean, se), 1).cpu().tolist()
                for N, (avg, err) in zip(sizes, stats):
                    rows.append(dict(n=N, t=t, margin=m, final=v, limit=ref, avg=avg, se=err))
            h = h + ((torch.rand_like(f) < f) & (r > 0))
            count += 1
        else:
            h = torch.binomial(r, f)
        b = 0.25 * b + s + C * h / n
        r = r - h + release
    assert count == len(times)
    assert bool(((r >= 0) & (r <= n) & (b >= 0) & (b <= 1)).all())
    elapsed = sync(device) - start
    return dict(
        seed=SEED,
        samples=samples,
        seconds=elapsed,
        device=torch.cuda.get_device_name() if str(device).startswith("cuda") else "cpu",
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        results=rows,
    )


if __name__ == "__main__":
    doc = run()
    Path("renewal_device.json").write_text(json.dumps(doc, separators=(",", ":"), allow_nan=False))
    print(doc["device"], len(doc["results"]), doc["seconds"])
