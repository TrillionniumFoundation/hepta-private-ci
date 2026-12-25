"""Score every message including the contractual end points and fully silent strings."""

import json
from pathlib import Path

import torch
from quotes import DQ, Q0

from abandonment import transmit
from amount_pair import encode_amount
from price_intervals import enclose


def sample():
    gen = torch.Generator().manual_seed(8621)

    def rnd():
        return torch.rand(12, 96, 3, dtype=torch.float64, generator=gen)

    flow = (0.02 + 0.22 * rnd(), Q0 + DQ * 0.9 * (2 * rnd() - 1))

    def cross(x):
        q = torch.linspace(0.081, 0.099, 37, dtype=torch.float64)
        return tuple(t[:, None] for t in torch.meshgrid(x, q, indexing="ij"))

    return dict(
        stream=flow,
        contact=cross(torch.linspace(-0.01, 0.01, 97, dtype=torch.float64)),
        stress=cross(
            torch.tensor(
                [-12.0, -8.0, -5.0, -1.0, 0.325, 0.34, 0.36, 0.8, 1.75],
                dtype=torch.float64,
            )
        ),
    )


def check(xq, k):
    x, q = xq
    z = encode_amount(x, q, k)
    msg, _ = transmit(z)
    rows = []
    for bits in (12, 16, 20, 24, 32):
        rounded = (msg * 2**bits).round() * 2.0**-bits
        a, b, c, d, uncertain = enclose(rounded, bits, k)
        inside = (a <= x) & (x <= b) & (c <= q) & (q <= d)
        if not bool(inside.all()):
            raise ArithmeticError(
                (
                    k,
                    bits,
                    int((~inside).sum()),
                    float((a - x).max()),
                    float((x - b).max()),
                    float((c - q).max()),
                    float((q - d).max()),
                )
            )
        row = {
            "bits": bits,
            "n": x.numel(),
            "covered": int(inside.sum()),
            "maybe_silent": int(uncertain.sum()),
        }
        for name, t, l, r in [("x", x, a, b), ("q", q, c, d)]:
            width = r - l
            row[name] = dict(
                max=float(width.max()),
                median=float(width.median()),
                mean=float(width.mean()),
                max_error=float(((r + l) / 2 - t).abs().max()),
            )
        rows.append(row)
    return rows


def run():
    torch.set_num_threads(1)
    out = {}
    for k in (1, 8):
        out[k] = {}
        for label, pair in sample().items():
            out[k][label] = check(pair, k)
            print(k, label, out[k][label][0]["covered"], flush=True)
    rejected = 0
    for a, b in [(0.0, 1.0), (1.066, 1.134), (1.085, 1.098)]:
        bad = torch.tensor([[[a, b]]], dtype=torch.float64)
        try:
            enclose((bad * 2**20).round() / 2**20, 20, 8)
        except ValueError:
            rejected += 1
    assert rejected == 3
    out["rejected"] = rejected
    return out


if __name__ == "__main__":
    Path("interval_check.json").write_text(
        json.dumps(run(), allow_nan=False, indent=1) + "\n"
    )
