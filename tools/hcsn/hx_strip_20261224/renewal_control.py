"""Independent long prefixes and moving margins with mean-zero conditional controls."""

# The standalone task inserts the price and tagged integrals here.
from renewal_job import BIAS, GAIN, C, fields, tagged, sync
from pathlib import Path
import torch
import math
import json

NSET = (4, 16, 64, 256, 1024, 4096)
LENGTHS = (3, 11, 43, 173, 701, 2803)
SHIFTS = (-3.0, -1.0, -0.25, 0.0, 0.25, 1.0, 3.0)
SEED = 651443
PILOT = 4096
SIZE = 98304


def load_drive(t):
    return 0.57 + 0.37 * math.sin(0.173 * t + 0.32) + 0.26 * math.cos(0.31 * t)


def propagate(A, V, dh, dl):
    bb, ba, ab, aa = A
    r, s, t = V
    return (
        bb * bb * r + 2 * bb * ba * s + ba * ba * t + C * C * dh,
        bb * ab * r + (bb * aa + ba * ab) * s + ba * aa * t - C * dh,
        ab * ab * r + 2 * ab * aa * s + aa * aa * t + dh + dl,
    )


@torch.no_grad()
def reference(times):
    b = a = torch.tensor(0.5, dtype=torch.float64)
    v = (0.0, 0.0, 0.0)
    out = []
    for k in range(max(times) - 1):
        u = load_drive(k)
        s, f, sx, fx = fields(BIAS - u - GAIN * b)
        A = (0.25 - GAIN * (sx + C * a * fx), C * f, GAIN * a * fx, 0.5 - f)
        v = propagate(A, v, a * f * (1 - f), 0.25 * (1 - a))
        b, a = 0.25 * b + s + C * a * f, 0.5 + 0.5 * a - a * f
        query = (float(BIAS - GAIN * b), float(GAIN * v[0].sqrt())) if k + 2 in times else None
        out.append((u, tuple(map(float, A)), query))
    return out


def advance(A, state, eh, el, vh, vl):
    b, a, v = state
    bb, ba, ab, aa = A
    return bb * b + ba * a + C * eh, ab * b + aa * a - eh + el, propagate(A, v, vh, vl)


def fit_controls(X, Y, pilot):
    # Pilot points estimate the coefficient and are then excluded from both estimates.
    scale = X[:, :pilot].square().mean(1, keepdim=True).sqrt().clamp_min(1.0e-15)
    X = X / scale
    a = X[:, :pilot]
    b = Y[:, :pilot]
    cov = a.transpose(1, 2) @ a
    eye = torch.eye(5, device=X.device, dtype=X.dtype)
    fit = torch.linalg.solve(
        cov + 0.00001 * pilot * eye, a.transpose(1, 2) @ (b - b.mean(1, keepdim=True))
    )
    v = Y[:, pilot:]
    return v, v - X[:, pilot:] @ fit


@torch.no_grad()
def run(device="cuda", sizes=NSET, samples=SIZE, times=LENGTHS, pilot=PILOT):
    torch.manual_seed(SEED)
    ref = reference(times)
    n = (
        torch.tensor(sizes, dtype=torch.float64, device=device)
        .reshape(-1, 1)
        .expand(-1, pilot + samples)
    )
    zero = torch.zeros_like(n)
    half = torch.full_like(n, 0.5)
    b = half
    r = n / 2
    state = (zero, zero, (zero, zero, zero))
    rows = []
    clock = sync(device)
    for k, (u, A, query) in enumerate(ref):
        s, f, _, _ = fields(BIAS - u - GAIN * b)
        release = torch.binomial(n - r, half)
        el = (release - 0.5 * (n - r)) / n
        vl = 0.25 * (n - r) / (n * n)
        if query is not None:
            rem = (r - 1).clamp_min(0.0)
            other = torch.binomial(rem, f)
            w, z, (v, d, e) = advance(
                A, state, (other - rem * f) / n, el, rem * f * (1 - f) / (n * n), vl
            )
            X = torch.stack((w, z, w * w - v, w * z - d, z * z - e), -1)
            center, sd = query
            readings = []
            for q in SHIFTS:
                last = center - q * sd / n.sqrt()
                readings.append(tagged(b, r, n, u, last, other, release))
            Y = torch.cat(readings, -1)
            base, corrected = fit_controls(X, Y, pilot)

            def stats(val):
                var, mean = torch.var_mean(val, 1)
                return mean, (var / samples).sqrt()

            summary = torch.stack((*stats(base), *stats(corrected)), -1)
            for m, parts in zip(sizes, summary.cpu().tolist()):
                spread = sd / math.sqrt(m)
                for j, q in enumerate(SHIFTS):
                    rows.append(
                        dict(
                            n=m,
                            t=k + 2,
                            scale=q,
                            spread=spread,
                            final=center - q * spread,
                            metrics=parts[3 * j : 3 * j + 3],
                        )
                    )
            h = other + ((torch.rand_like(f) < f) & (r > 0))
        else:
            h = torch.binomial(r, f)
        state = advance(A, state, (h - r * f) / n, el, r * f * (1 - f) / (n * n), vl)
        b = 0.25 * b + s + C * h / n
        r = r - h + release
    assert bool(((r >= 0) & (r <= n) & (b >= 0) & (b <= 1)).all())
    seconds = sync(device) - clock
    return dict(
        device=torch.cuda.get_device_name() if str(device).startswith("cuda") else "cpu",
        seed=SEED,
        pilot=pilot,
        samples=samples,
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        seconds=seconds,
        results=rows,
    )


if __name__ == "__main__":
    record = run()
    Path("fluct_device.json").write_text(json.dumps(record, separators=(",", ":"), allow_nan=False))
    print(record["device"], len(record["results"]), record["seconds"])
