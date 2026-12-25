"""Cross the interface at prescribed multiples of the state fluctuation scale."""

import json
from pathlib import Path
import math
import torch
from scipy.stats import binom
import numpy as np
import renewal_correction as q
import renewal_exact as ex
import renewal_control as ctrl

SIZES = tuple(4**i for i in range(1, 10))
ROUTES = ("plain", "touch", "moving", "value")


@torch.no_grad()
def pair(n):
    # Full probability sum. Use the mass derivative, independent of the tagged difference.
    h = torch.arange(n // 2 + 1, dtype=torch.float64)
    p = 0.625
    w = torch.from_numpy(binom.pmf(h.numpy(), n // 2, p))
    assert abs(float(w.sum()) - 1) < 1.0e-9
    w = w / w.sum()
    score = 0.75 * (h - p * n / 2) / (p * (1 - p))
    a = 0.75 - h / n
    b = 0.125 + 27 / 64 + q.c * h / n
    mid = 0.125 + 27 / 64 + q.c * p / 2
    sd = q.g * q.c * math.sqrt(0.5 * p * (1 - p) / n)
    for z in ctrl.SHIFTS:
        v = q.BIAS - q.g * mid - z * sd
        y, db, _, du = ex.sim.last(b, a, v)
        target = float(w @ y)
        pen = float(w @ ((y - target) * score))
        first = 0.25 * float(w @ db) + q.g * pen
        yield dict(
            n=n,
            t=2,
            kind="b",
            scale=z,
            spread=sd,
            x=[0.5, 0.65, v],
            truth=target,
            grad=[first, pen, float(w @ du)],
        )


def evaluate(x, n, kind):
    val = q.full(x, n, kind)
    dv = torch.autograd.grad(val.sum(), x)[0]
    limits = torch.stack([ex.limit(row, kind) for row in x.unbind(0)])
    plain = torch.autograd.grad(limits.sum(), x)[0]
    methods = {m: q.slopes(x, n, kind, m) for m in ROUTES[:-1]}
    assert (methods["plain"] - plain).abs().max() < 1.0e-12
    methods["value"] = dv
    return val.detach(), limits.detach(), methods


def panel(rows):
    x = torch.tensor([r["x"] for r in rows], dtype=torch.double, requires_grad=True)
    n = torch.tensor([r["n"] for r in rows], dtype=torch.double)
    kind = rows[0]["kind"]
    val, limit, methods = evaluate(x, n, kind)
    for i, r in enumerate(rows):
        r.update(
            corrected=float(val[i]),
            plain=float(limit[i]),
            slopes={m: a[i].tolist() for m, a in methods.items()},
        )


def run():
    torch.set_num_threads(1)
    rows = []
    for n in SIZES:
        rows.extend(pair(n))
    panel(rows)
    small = []
    for r in json.loads(Path(__file__).with_name("renewal_exact.json").read_text())["cases"]:
        item = dict(n=r["n"], kind=r["kind"], t=r["t"], x=r["x"], truth=r["value"], grad=r["true"])
        panel([item])
        small.append(item)
    return dict(grid=rows, small=small)


def summary(rows):
    for key, batch in rows.items():
        print(key)
        for n in sorted(set(a["n"] for a in batch)):
            part = [a for a in batch if a["n"] == n]
            v = [max(abs(a[m] - a["truth"]) for a in part) for m in ("plain", "corrected")]

            def error(a, m):
                return float(abs(np.subtract(a["slopes"][m], a["grad"])).sum())

            d = [max(error(a, m) for a in part) for m in ROUTES]
            print(
                n,
                *(f"{x:.6g}" for x in v + d),
                sum(error(a, "value") < error(a, "plain") for a in part),
            )


if __name__ == "__main__":
    doc = run()
    summary(doc)
    Path("renewal_panel.json").write_text(
        json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n"
    )
