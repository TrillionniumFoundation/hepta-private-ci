"""Endpoint distances computed solely from the absolute boundary, never the hidden drive."""

import json
from pathlib import Path
import torch
import math
import argparse
import restart_wire as w

FLOATS = {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}
INTEGERS = {"log8": 8, "log12": 12, "log16": 16}
CODES = (*FLOATS, *INTEGERS)
GAIN = 1 << 15
DISTANCE = 31


def interval():
    t, o, b, r, l, lo, hi, *_ = w.constants()
    return float(t.base + t.slope * lo), float(w.scale()[0]), float(t.base + t.slope * hi)


def coordinate(y):
    if y.dtype != torch.double:
        raise TypeError("pricing is double precision")
    low, center, high = interval()
    return torch.where(y < center, -(y - low) / (center - low), (high - y) / (high - center))


def quantize(y, code):
    """Return symbols, validity and a flag for a relative-error bound."""
    low, mid, high = interval()
    t = coordinate(y)
    valid = (y > low) & (y < high) & (t.abs() <= 1) & (t != 0)
    if code in FLOATS:
        kind = FLOATS[code]
        raw = GAIN * t
        symbol = raw.to(kind)
        return (
            symbol,
            valid & (symbol != 0) & symbol.isfinite(),
            valid & (raw.abs() >= torch.finfo(kind).tiny),
        )
    if code not in INTEGERS:
        raise ValueError("unknown code")
    bits = INTEGERS[code]
    cap = (1 << (bits - 1)) - 1
    dist = -torch.log(t.abs())
    legal = valid & (dist <= DISTANCE)
    k = torch.round(torch.where(legal, dist, 0.0) * (cap / DISTANCE)).long()
    symbol = torch.where(t < 0, -k - 1, k)
    return symbol.to(torch.int8 if bits == 8 else torch.int16), legal, legal


def encode(y, code):
    """Strict encoding of a whole message, refusing to substitute a legal value."""
    t, valid, _ = quantize(y, code)
    if not valid.all():
        raise ValueError("outside message range")
    return t


def decode(t, code):
    low, mid, high = interval()
    if code in FLOATS:
        if t.dtype != FLOATS[code]:
            raise TypeError("symbol dtype")
        a = t.double() / GAIN
        if not ((a.abs() <= 1) & (a != 0)).all():
            raise ValueError("illegal distance")
    else:
        bits = INTEGERS[code]
        if t.dtype != (torch.int8 if bits == 8 else torch.int16):
            raise TypeError("integer type")
        m = (1 << (bits - 1)) - 1
        v = t.long()
        k = torch.where(v < 0, -1 - v, v)
        if not (k <= m).all():
            raise ValueError("range")
        r = torch.exp(-k.double() * (DISTANCE / m))
        a = torch.where(v < 0, -r, r)
    out = torch.where(a < 0, low - a * (mid - low), high - a * (high - mid))
    if not ((out > low) & (out < high)).all():
        raise ValueError("rounded to endpoint")
    return out


def bound(code):
    if code in FLOATS:
        eps = torch.finfo(FLOATS[code]).eps / 2
        return -math.log1p(-eps) + 0.518 * eps
    tau = DISTANCE / (2 * ((1 << (INTEGERS[code] - 1)) - 1))
    return tau + 0.518 * math.expm1(tau)


def least(x, target):
    a = x.flatten(0, -2)
    a = torch.cat((a, torch.ones_like(a[:, :1])), 1)
    t = w.inverse(target).flatten(0, -2)
    result = torch.linalg.lstsq(a, t, driver="gelsd")
    if int(result.rank) != a.size(1):
        raise ArithmeticError("rank")
    return result.solution, float(result.singular_values.min())


def affine(x, a):
    return x @ a[:-1] + a[-1]


def writes():
    seed = torch.Generator().manual_seed(183305)

    def rnd(*shape):
        return torch.randn(*shape, dtype=torch.double, generator=seed)

    x = rnd(32, 9, 6)
    test = rnd(32, 33, 6)
    w0 = 0.2 * rnd(7, 5)
    w1 = 0.16 * rnd(6, 4)

    def forward(x, a, b):
        y = w.recurrence(affine(x, a))[0]
        q = w.recurrence(affine(w.normalize(y), b))[0]
        return y, q

    p, q = forward(x, w0, w1)
    target = forward(test, w0, w1)[1]

    def norm(a):
        return float(torch.linalg.norm(a))

    out = {}
    for k in CODES:
        v = decode(encode(p, k), k)
        u = decode(encode(q, k), k)
        z = w.normalize(v)
        a, s0 = least(x, v)
        b, s1 = least(z, u)
        E0 = norm(w.inverse(v) - affine(x, w0))
        E1 = norm(w.inverse(u) - affine(w.normalize(p), w1))
        db = norm(z - w.normalize(p)) * float(torch.linalg.matrix_norm(w1[:-1], 2))
        assert norm(a - w0) <= E0 / s0 + 1e-12
        assert norm(b - w1) <= (E1 + db) / s1 + 1e-12
        actual = forward(test, a, b)[1]
        out[k] = dict(
            errors=[norm(a - w0), norm(b - w1)],
            bound=[E0 / s0, (E1 + db) / s1],
            sv=[s0, s1],
            test=float((w.normalize(actual) - w.normalize(target)).abs().max()),
        )
    return out


def diagnostics(y, x, k):
    t, ok, domain = quantize(y, k)
    # Replacing a rejected token is only for vectorization. Score consecutive valid prefixes.
    substitute = encode(torch.full_like(y, w.scale()[0]), k)
    t = torch.where(ok, t, substitute)
    restored = decode(t, k)
    prefix = ok.int().cumprod(-2).bool()
    normal = (ok & domain).int().cumprod(-2).bool()
    recovered = w.inverse(restored)
    err = abs(recovered - x)
    change = abs(w.normalize(restored) - w.normalize(y))

    def sample(v, mask):
        return float(v[mask].max()) if mask.any() else None

    return dict(
        illegal=int((~ok).sum()),
        outside=int((~domain).sum()),
        prefix=int(prefix.sum()),
        inside=int(normal.sum()),
        max_all=sample(err, prefix),
        max_valid=sample(err, normal),
        max_message=sample(change, ok),
        analytic=bound(k),
    )


def directional():
    d = torch.arange(-21, 21.0001, 0.001, dtype=torch.double)
    m = w.boundary(d)
    out = {}
    for k in CODES:
        t, ok, norm = quantize(m, k)

        def sides(mask):
            r = d[mask]
            return [float(r.min()), float(r.max())]

        out[k] = dict(available=sides(ok), normal=sides(norm & ok))
    return out


def run(length):
    torch.set_num_threads(1)
    torch.manual_seed(97381)
    raw = torch.rand(length, 8, dtype=torch.double) * 2 - 1
    ranges = (1, 3, 6, 8, 10, 12, 18)
    batch = torch.cat([q * raw for q in ranges], 1)
    msg = w.recurrence(batch)[0]
    rows = []
    for d, x, y in zip(ranges, batch.split(8, 1), msg.split(8, 1)):
        tests = {k: diagnostics(y, x, k) for k in CODES}
        row = dict(limit=d, count=x.numel(), codes=tests)
        print(
            d, [(k, t["illegal"], t["outside"], t["max_all"]) for k, t in tests.items()], flush=True
        )
        rows.append(row)
    return dict(rows=rows, directional=directional(), writes=writes())


if __name__ == "__main__":
    ar = argparse.ArgumentParser()
    ar.add_argument("--length", type=int, default=4096)
    a = ar.parse_args()
    doc = run(a.length)
    print(doc["directional"], doc["writes"])
    if a.length == 4096:
        Path("restart_precision.json").write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
