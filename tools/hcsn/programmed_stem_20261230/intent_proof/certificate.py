"""Outward error ledger for the two frozen numerical paths, relative to one another."""
from fractions import Fraction as F
from math import ceil
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from hia_theta import positive_grid
from intent.weights import load
from stem import advance

U = F(1, 1 << 53)
Q = 1 << 48
GRID = 1 << 150
TAU = F(1e-10)


def check(ok):
    if not ok:
        raise ValueError("failed assumption or certificate")


def upper(x):
    return F(ceil(x * GRID), GRID)


def corners():
    # Every event reaches advance as a 2-by-7 lane block. The two signs
    # include both +0 and -0. Fixed-drive transitions are affine before
    # the last operations round. See README for the residual allowance.
    bb, aa = [], []
    for i in range(17):
        z = np.stack([np.full(7, float(i)), -np.full(7, float(i))]) * .05
        for b in [0., 1.]:
            for a in [0., 1.]:
                out = advance(z, np.full_like(z, b), np.full_like(z, a), 1.)
                bb.extend(out[0].ravel())
                aa.extend(out[1].ravel())
    check(.08 < min(bb) <= max(bb) < .84 and .30 < min(aa) <= max(aa) < .96)
    return dict(corners=len(bb), b=[min(bb), max(bb)], a=[min(aa), max(aa)])


def bounds():
    model = load()
    check(model["dt"] == 1. and model["scale"] == .05)
    p, h = map(F, (model["peak"], model["total"]))
    check(0 < p <= 1 and 0 < h <= 1)
    w = np.array(model["readout"], float)
    c = list(map(F, w / w.sum()))
    check(all(0 < v <= t for v, t in zip(c, [F(".621"), F(".191"), F(".191")], strict=True)))
    check(sum(c) <= F("1.001"))
    decay = 1 + model["early"] * np.exp(-np.arange(512)/4.)
    check(np.all(decay > 0) and max(decay) < 1.081)
    rates, mix, _ = positive_grid()
    g = list(map(F, -np.expm1(-rates)))
    w = list(map(F, mix))
    check(len(g) == len(w) == 27 and all(0 <= v <= 1 for v in g))
    check(min(w) > 0 and sum(w) <= 1 + 2*U)
    G = [F(round(v * Q), Q) for v in g]
    check(G == list(map(F, np.rint(-np.expm1(-rates)*Q)/Q)))
    f = [F(0)]*27
    q = [F(0)]*27
    total = peak = F(0)
    errors = [F(0)]
    report = {}
    for n in range(1, 513):
        for j in range(27):
            f[j] = upper((1 - g[j])*f[j] + 8*U)
            q[j] = upper((1 - G[j])*q[j] + abs(G[j] - g[j])
                         + (G[j] + int(0 < G[j] < 1))/(2*Q))
        check(max(f) < F("1e-12"))
        dot = sum(v*(a+b) for v,a,b in zip(w,f,q,strict=True)) + 56*U
        diff = F("1.081")*6*F(".191")*dot + 96*U
        total += diff
        peak = max(peak, diff)
        # Worst sum of subtree sizes over binary reduction trees.
        reduction = F("3.73") * U * (n*(n+1)//2 - 1)
        end = 6*U*F("3.73")*(p+h*n)
        e = p*peak + h*(total + 2*reduction) + end
        check(errors[-1] <= e < F("4.6e-11"))
        errors.append(e)
        if n in (1, 2, 22, 128, 256, 512):
            def units(x):
                return ceil(x * 10**18)
            report[n] = dict(theta_pair=units(dot), one_event=units(diff),
                             reduction_both=units(2*h*reduction), total_score=units(e))
    return errors, dict(transition=corners(), bounds_in_1e_minus_18=report,
                        modes=len(w), half_tie_budget=bool(2*max(errors)<TAU))


def stable(scores, error):
    """Sufficient coverage of a class or abstention under a score perturbation."""
    ordered = sorted(map(F, scores))
    top = ordered[-1]
    gap = top - ordered[-2]
    positive = top - error > TAU and (gap - 2*error)*(1-U) >= TAU
    reject = top + error <= TAU or (gap + 2*error)*(1+U) < TAU
    if positive:
        return int(np.argmax(scores))
    if reject:
        return -1
    return None


if __name__ == "__main__":
    import json
    print(json.dumps(bounds()[1], indent=2, sort_keys=True))
