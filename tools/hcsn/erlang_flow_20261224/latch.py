"""Directed rational interval checks for storage and cascading with bounded drive error."""

from fractions import Fraction as F
from functools import cache
import json

GRID = 10**12
B = F(1237, 3150)
K = F(185, 81)
A = F(67, 900)
U = F(1472, 14175)
W = F(64, 945)
H = F(17863, 10000)
NOISE = F(1, 50)
LOW = (F(14, 100), F(27, 100), F(7, 10), F(1))
HIGH = (F(58, 100), F(68, 100), F(28, 100), F(55, 100))
ANY = (F(0), F(1), F(0), F(1))


def down(x):
    return F((x.numerator * GRID) // x.denominator, GRID)


def up(x):
    return -down(-x)


def minus_exp(x):
    # Enclose exp(-x/16) by alternating partial sums, then square four times.
    assert 0 <= x <= 16
    t = x / 16
    term = total = F(1)
    for k in range(1, 13):
        term *= -t / k
        total += term
    lo, hi = down(total - term * t / 13), up(total)
    for _ in range(4):
        lo, hi = down(lo * lo), up(hi * hi)
    return lo, hi


@cache
def enclose(x):
    lo, hi = minus_exp(abs(x))
    if x <= 0:
        return (
            F(0),
            F(0),
            F(1),
            F(1),
            down(1 - F(3, 8) * hi**2),
            up(1 - F(3, 8) * lo**2),
        )
    c0 = 1 + (-K * hi / 4 + A * lo**3 + (U + W * x) * lo**4) / B
    c1 = 1 + (-K * lo / 4 + A * hi**3 + (U + W * x) * hi**4) / B
    return (
        max(F(0), down(c0)),
        min(F(1), up(c1)),
        down((1 + 3 * x) * lo**3),
        min(F(1), up((1 + 3 * x) * hi**3)),
        down((F(5, 8) + x / 2) * lo**2),
        up((F(5, 8) + x / 2) * hi**2),
    )


def advance_box(box, signal, parts, pulse_noise=F(0)):
    b0, b1, a0, a1 = box
    corners = []
    for i in range(parts):
        low = b0 + i * (b1 - b0) / parts
        high = b0 + (i + 1) * (b1 - b0) / parts
        min_x = H - signal[1] - NOISE - 3 * high
        max_x = H - signal[0] + NOISE - 3 * low
        c0, _, _, p1, _, f1 = enclose(min_x)
        _, c1, p0, _, f0, _ = enclose(max_x)
        b_lo = low / 4 + 3 * (3 * c0 + 9 * p0 + 4 * a0 * f0) / 64
        b_hi = high / 4 + 3 * (3 * c1 + 9 * p1 + 4 * a1 * f1) / 64
        ready = [F(1, 2) + (F(1, 2) - f) * a for a in (a0, a1) for f in (f0, f1)]
        corners.append(
            (down(b_lo), min(F(1), up(b_hi)), down(min(ready)), up(max(ready)))
        )
    result = tuple((min if j % 2 == 0 else max)(v) for j, v in enumerate(zip(*corners)))

    return (
        max(F(0), result[0] - 3 * pulse_noise / 16),
        min(F(1), result[1] + 3 * pulse_noise / 16),
        max(F(0), result[2] - pulse_noise),
        min(F(1), result[3] + pulse_noise),
    )


def inside(box, target):
    return all(
        lo >= 0
        for lo in [
            box[0] - target[0],
            target[1] - box[1],
            box[2] - target[2],
            target[3] - box[3],
        ]
    )


def run():
    out = {}
    allowed = F(1, 100)
    for label, target, signal in [("low", LOW, (-6, -3)), ("high", HIGH, (3, 6))]:
        held = advance_box(target, (0, 0), 64, allowed)
        wire = [20 * (b - F(17, 40)) for b in target[:2]]
        box = ANY
        trace = []
        for _ in range(5):
            box = advance_box(box, signal, 32, allowed)
            trace.append(list(map(float, box)))
        info = dict(
            target=list(map(float, target)),
            hold_enclosure=list(map(float, held)),
            input=list(signal),
            wire=list(map(float, wire)),
            written=trace,
            invariant=inside(held, target),
            reachable=inside(box, target),
        )
        assert signal[0] <= wire[0] <= wire[1] <= signal[1]
        if not info["invariant"] or not info["reachable"]:
            raise ValueError(info)
        out[label] = info
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
