"""Selective one-bit recall with a single direction written from terminal labels only."""

from pathlib import Path
import json
import time
import numpy as np
import torch
from quotes import velocity, boundary, Q0, DQ
from paired import RHO
from fit_quotes import Model, coefficients
from bench import build

DIM = 24
SIZES = [1, 4, 16, 64, 256]


def sample(g, axis, n, groups):
    index = g.integers(groups, size=n)
    y = g.integers(2, size=(n, groups)) * 2 - 1
    sign = -np.ones_like(y)
    sign[np.arange(n), index] = 1
    noise = g.normal(size=(n, groups, DIM))
    noise *= g.uniform(0, 0.25, (n, groups, 1)) / np.linalg.norm(
        noise, axis=-1, keepdims=True
    )
    cue = sign[..., None] * axis + noise
    return cue, y, y[np.arange(n), index]


def learn(cue, sign, label):
    v = np.einsum("i,ij,ijk->k", label, sign, cue)
    if np.linalg.norm(v) < 1.0e-12:
        raise ArithmeticError("unidentified")
    return v / np.linalg.norm(v)


def smooth(x):
    v = x.clamp(0, 1)
    return v.square() * (3 - 2 * v)


def gain(m, u, c):
    return 6 * (1 - smooth(c + 0.5) * (1 - smooth(m * u / 0.0015)))


def rate(m, u, c):
    return velocity(u, Q0 + DQ * torch.tanh(gain(m, u, c) * m))


def replay(scores, drive, pricing=None, terminal_only=False):
    # First coordinate is a batch of independently fitted directions.
    m = torch.zeros_like(scores[..., 0])
    h = torch.zeros_like(m)
    phase = torch.zeros_like(m)
    for t in range(drive.size(-1)):
        u = drive[..., t]
        for _ in range(6):
            k = gain(m, u, scores[..., t])
            p = torch.tanh(k * m)
            v = (
                velocity(u, Q0 + DQ * p)
                if pricing is None
                else pricing.rate(u.expand_as(m), p)
            )
            ac = (
                RHO
                / torch.pi
                * torch.sin(torch.pi * v)
                * torch.cos(2 * torch.pi * (phase + 0.5 * v))
            )
            h = 0.5 * h + ac
            phase = phase + v
            m = 0.5 * m + v - 0.5
    if terminal_only:
        return m
    y = torch.stack([m + h, m - h], -1)
    if y.abs().max().item() > 1 + 1.0e-9:
        raise ArithmeticError("wire")
    return m, boundary(Q0 + DQ * y)


def baseline(sign, score, pricing):
    # Fixed gain and content-only have no access to the marker. Here all six-frame
    # values have equal absolute size, so the latter uses the content gate only.
    u = 0.09 * sign
    m = torch.zeros((4, len(sign)), dtype=torch.float64)
    ks = m.new_tensor([0.0, 4.0, 6.0, 0.0])[:, None]
    linear = torch.zeros_like(score[..., 0])
    for i in range(u.shape[-1]):
        b = smooth(score[..., i] + 0.5)
        linear = (1 - b) * linear + b * sign[:, i]
        for _ in range(6):
            x = u[:, i].expand_as(m)
            k = ks.expand_as(m).clone()
            k[3] = 6 * smooth(x[3] * m[3] / 0.0015)
            m = 0.5 * m + pricing.rate(x, torch.tanh(k * m)) - 0.5
    att = (torch.softmax(10 * score, -1) * sign).sum(-1)
    return m, linear, att


def test(seed, n, groups, g, axis, ws, pricing):
    x, s, y = sample(g, axis, n, groups)
    labels = torch.from_numpy(y)
    symbol = torch.from_numpy(s).double()
    c = torch.tensor(np.einsum("ntd,id->int", x, np.array(ws)))
    m, B = replay(c, 0.09 * symbol, pricing)
    # The receiver has only b+ and b-. Strict order of b implies m>0 iff
    # b+ > b(q0 - DQ*y-). Recover both signed pressures independently.
    lo, hi = torch.full_like(B, -1.0), torch.full_like(B, 1.0)
    for _ in range(40):
        z = (lo + hi) / 2
        mask = boundary(Q0 + DQ * z) < B
        lo, hi = torch.where(mask, z, lo), torch.where(mask, hi, z)
    decoded = ((lo + hi) * 0.5).mean(-1)
    error = float((decoded - m).abs().max())
    if error > 3e-11:
        raise ArithmeticError("packet recovery")
    blind, lin, att = baseline(symbol, c, pricing)

    def correct(a):
        return ((a > 0) == (labels > 0)).sum(-1).tolist()

    check = dict()
    if seed in (0, 1, 2):
        size = 32
        exact, Z = replay(c[:, :size], 0.09 * symbol[:size])
        diff = (Z - B[:, :size]).abs().max().item()
        check = dict(
            full_exact=size * len(ws),
            max_packet=diff,
            max_mean=float((exact - m[:, :size]).abs().max()),
            decision_changes=int(((exact > 0) != (decoded[:, :size] > 0)).sum()),
        )
    return dict(
        n=n,
        groups=groups,
        decoded_error=error,
        hcsn=correct(decoded),
        linear=correct(lin),
        attention=correct(att),
        blind=correct(blind),
        **check,
    )


def differentiate():
    # Interior control path, deliberately away from a constant part of the marker.
    g = torch.Generator().manual_seed(5151)
    x = torch.randn(16, 3, DIM, generator=g, dtype=torch.float64) * 0.10
    w = torch.randn(DIM, generator=g, dtype=torch.float64)
    w = (w / w.norm()).requires_grad_()
    y = torch.randn(DIM, generator=g, dtype=torch.float64)
    y /= y.norm()
    u = torch.tensor([-0.09, 0.09, -0.09], dtype=torch.float64).expand(16, 3)

    def value(a):
        m, z = replay(x @ a, u)
        return ((z.mean(-1) - 1.1) ** 2).mean()

    grad = torch.autograd.grad(value(w), w)[0]
    bp = float(grad @ y)
    with torch.no_grad():
        eps = 1.0e-5
        fd = float((value(w + eps * y) - value(w - eps * y)) / (2 * eps))
    if abs(bp - fd) > 1.0e-8 or abs(bp) < 1.0e-10:
        raise ArithmeticError((bp, fd))
    return dict(bp=bp, fd=fd, error=abs(bp - fd))


def run():
    torch.set_num_threads(1)
    t0 = time.perf_counter()
    pricing = Model(build("hx_bp", 53, "cpu").double(), coefficients(), True)
    check = differentiate()
    rows = []
    with torch.inference_mode():
        for seed in range(20):
            g = np.random.default_rng(3024 + seed)
            axis = g.normal(size=DIM)
            axis /= np.linalg.norm(axis)
            train = sample(g, axis, 256, 12)
            ws = [learn(*(a[:k] for a in train)) for k in SIZES]
            cos = [float(w @ axis) for w in ws]
            short = test(seed, 512, 12, g, axis, ws, pricing)
            long = test(seed, 128, 64, g, axis, ws[-1:], pricing)
            if any(
                c >= 0.75 and a != 512 for c, a in zip(cos, short["hcsn"], strict=True)
            ):
                raise ArithmeticError("mark guarantee")
            if cos[-1] >= 0.75 and long["hcsn"] != [128]:
                raise ArithmeticError("long")
            rows.append(dict(seed=seed, cosine=cos, short=short, long=long))
            print(
                seed,
                short["hcsn"],
                long["hcsn"],
                round(time.perf_counter() - t0, 2),
                flush=True,
            )
    return dict(
        seeds=20,
        sizes=SIZES,
        dims=DIM,
        rows=rows,
        grad=check,
        seconds=time.perf_counter() - t0,
    )


if __name__ == "__main__":
    Path("selective.json").write_text(
        json.dumps(run(), allow_nan=False, separators=(",", ":")) + "\n"
    )
