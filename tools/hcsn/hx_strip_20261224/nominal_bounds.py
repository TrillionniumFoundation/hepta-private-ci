"""Rational sufficient gains for the whole path of the quantized spline model."""

from fractions import Fraction as F
from hashlib import sha256
import math
import json
import numpy as np
from nominal_flow import grid, Nominal, UNIT, MINX, MINU, TICKS, XS, TS, RATES, PERSIST


def ceiling(x, n=10**6):
    return math.ceil(x * n) / n


def cosh_square(x):
    # Upper bound on (cosh(2*x)+1)/2 by the positive power series and a geometric tail.
    if x > 10:
        raise ArithmeticError("unsupported pressure")
    z = 2 * x
    s = F(1)
    t = F(1)
    for k in range(1, 19):
        t *= z * z / ((2 * k - 1) * (2 * k))
        s += t
    r = z * z / (37 * 38)
    return (1 + s + t * r / (1 - r)) / 2


def envelopes(table):
    result = []
    for k in range(1, TICKS + 1):
        # Position in [.1,.3], elapsed time in [.05*k,.15*k].
        bank = table[40 * k - 1 - MINU : 120 * k + 2 - MINU, 99 - MINX : 302 - MINX]
        s, c, p = bank.transpose(2, 0, 1)
        h = 8 * c + 6 * (p - s)
        diff = np.diff(h, axis=1) * XS

        def bound(z, axis, scale):
            return F(int(abs(np.diff(z, axis=axis)).max()) * scale, UNIT)

        result.append(
            dict(
                h=F(int(abs(h).max()), UNIT),
                lo=F(min(0, int(h.min())), UNIT),
                hi=F(max(0, int(h.max())), UNIT),
                hx=bound(h, 1, XS),
                hu=bound(h, 0, TS),
                sx=bound(s, 1, XS),
                su=bound(s, 0, TS),
                fall=F(int(-diff.max()), UNIT),
            )
        )
    assert result[0]["fall"] > 0
    return result


def prove(ages, retain, center):
    r = F(str(retain))
    dt = F(1, 20)

    def terms(field):
        return [s[field] for s in ages]

    def total(z):
        return sum(r**k * v for k, v in enumerate(z))

    def increment(z):
        return total([v + u for v, u in zip(z, [0] + z[:-1])])

    sx = terms("sx")
    sub = [v * (k + 1) * dt for k, v in enumerate(terms("su"))]
    tail = r**TICKS
    reuse = r**3
    denom = 1 - tail - reuse * total([1] * TICKS)
    out = dict(retain=retain)
    if denom <= 0:
        return dict(**out, cause="renewal")
    ax = (reuse * increment(sx) + tail * sx[-1]) / denom
    ab = (reuse * increment(sub) + tail * sub[-1]) / denom
    y = total(terms("h"))
    x = total(terms("hx")) + y * ax
    b = dt * total([(k + 1) * v for k, v in enumerate(terms("hu"))]) + y * ab
    f = 1 - b - F(15, 1000) * x
    g = (1 - r) * ages[0]["fall"] - (x - ages[0]["hx"])
    if f > 0:
        out["forward_upper"] = ceiling(F(85, 1000) * x / f)
    out.update(inverse_gap_lower=-ceiling(-g), forward_gap_lower=-ceiling(-f))
    if g > 0:
        margin = max(abs(total(terms("lo")) - center), abs(total(terms("hi")) - center))
        L = F(27, 13) * cosh_square(margin)
        out.update(
            centered_bound=ceiling(margin),
            recovered_upper=ceiling(((L + b) / g + F(15, 1000)) / F(85, 1000)),
        )
    return out


def calculate(growth):
    table = grid(growth)
    op = Nominal(growth)
    s, c, p = op.moments(0.1, 0.2)
    center = F(float(8 * c + 6 * (p - s)))
    bounds = envelopes(table)
    studies = [prove(bounds, r, center) for r in PERSIST]
    return dict(
        growth=growth,
        center=float(center),
        controls=sha256(table.astype("<i8").tobytes()).hexdigest(),
        ages=[{k: float(v) for k, v in b.items()} for b in bounds],
        cases=studies,
    )


if __name__ == "__main__":
    print(json.dumps([calculate(g) for g in RATES], indent=2, allow_nan=False))
