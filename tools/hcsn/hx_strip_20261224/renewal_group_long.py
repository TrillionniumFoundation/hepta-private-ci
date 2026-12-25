"""Bounded-noise count trials at moving contact, with a zero-mean tangent control."""

import json
from pathlib import Path
import time
import torch
from renewal_job import fields, drive, BIAS, C, GAIN as G, last
from renewal_group import distribution, count

LENGTHS = (2, 5, 16, 62, 127, 512, 2048)
SIZES = (4, 8, 16, 64, 256, 1024)
MOVES = (-1.0, 0.0, 1.0, None)
TRIALS = 24576
SEED = 415182


def local(b, r, n, u, end):
    s, f, sx, fx = fields(BIAS - u - G * b)
    H, W = distribution(r, f)
    # Terminal mean is affine in the pre-terminal ready share. Integrate release exactly.
    bn = 0.25 * b[..., None] + s[..., None] + C * H.double() / n[..., None]
    an = (0.5 * (n + r).double()[..., None] - H.double()) / n[..., None]
    val, db, _, du = last(bn, an, end[..., None])
    mean = (val * W).sum(-1)
    last_u = (du * W).sum(-1)
    j = H[..., 1]
    a = torch.where(j == 0, 0.0, torch.where(j == r, 1.0, 0.5 + j - r * f))
    diff = a * (val[..., 1] - val[..., 0]) + (1 - a) * (val[..., 2] - val[..., 1])
    pen = -sx * (db * W).sum(-1) - r * fx * diff
    return mean, pen, last_u


def fixed(b, a, u):
    s, f, sx, fx = fields(BIAS - u - G * b)
    first = -sx - C * a * fx
    return (
        0.25 * b + s + C * a * f,
        0.5 + 0.5 * a - a * f,
        (0.25 + G * first, C * f, G * a * fx, 0.5 - f),
        first,
        a * fx,
    )


def stat(x):
    return x.mean(1), x.std(1) / x.shape[1] ** 0.5


def sync(device):
    if str(device).startswith("cuda"):
        torch.cuda.synchronize()
    return time.perf_counter()


@torch.no_grad()
def run(device="cuda", lengths=LENGTHS, sizes=SIZES, trials=TRIALS):
    if device == "cpu":
        torch.set_num_threads(1)
    torch.manual_seed(SEED)
    n = torch.tensor(sizes, dtype=torch.long, device=device)[:, None]
    b = torch.full((len(n), trials), 0.5, dtype=torch.double, device=device)
    r = (n // 2).expand_as(b).clone()
    ba = aa = b[:, :1].clone()
    eb = ea = torch.zeros_like(b)
    largest = torch.zeros_like(ba)
    records = []
    begin = sync(device)
    for t in range(max(lengths) - 1):
        u = drive(t)
        s, f, _, _ = fields(BIAS - u - G * b)
        bb, ab, M, dp, da = fixed(ba, aa, u)
        j, k, l, m = M
        if t + 2 in lengths:
            for v in MOVES:
                offset = 0.28 if v is None else v * G * C / n.double()
                end = BIAS - G * bb - offset
                value, vb, va, z = last(bb, ab, end)
                pen = vb * dp + va * da
                obs = local(b, r, n, u, end)
                # Conditional update through t+1. Noise in the two remaining frames is integrated.
                control = vb * (j * eb + k * ea) + va * (l * eb + m * ea)
                W = torch.stack(
                    (
                        *stat(obs[0] - value),
                        *stat(obs[0] - value - control),
                        *stat(obs[1] - pen),
                        *stat(obs[2] - z),
                    ),
                    -1,
                )
                refs = torch.cat((end, value, pen, z), -1)
                for N, Q, y in zip(sizes, refs.cpu().tolist(), W.cpu().tolist(), strict=True):
                    records.append(dict(n=N, steps=t + 2, shift=v, end=Q[0], limit=Q[1:], delta=y))
        h = count(r, f, torch.rand_like(b))
        releases = count(n - r, torch.full_like(b, 0.5), torch.rand_like(b))
        dh = (h - r * f) / n
        dl = (releases - 0.5 * (n - r).double()) / n
        eb, ea = j * eb + k * ea + C * dh, l * eb + m * ea + dl - dh
        b = 0.25 * b + s + C * h.double() / n
        r = r - h + releases
        ba, aa = bb, ab
        largest = torch.maximum(
            largest, torch.maximum((b - ba).abs() * n, (r - aa * n).abs()).amax(1, keepdim=True)
        )
    assert bool((largest < 2.5 / (1 - 0.7625)).all())
    assert bool(((b >= 0) & (b <= 1) & (r >= 0) & (r <= n)).all())
    return dict(
        device=torch.cuda.get_device_name() if str(device).startswith("cuda") else "cpu",
        seed=SEED,
        samples=trials,
        torch=str(torch.__version__),
        seconds=sync(device) - begin,
        peaks=largest.flatten().cpu().tolist(),
        rows=records,
    )


if __name__ == "__main__":
    result = run()
    Path("group_device.json").write_text(
        json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
    )
    print(result["device"], len(result["rows"]), result["seconds"])
