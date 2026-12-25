"""Outward error bounds for the Q26 algorithm, independent of the sample grid."""

import hashlib
import json
from fractions import Fraction as F
from math import factorial
from pathlib import Path
import re

S = 1 << 26
EPS = F(1, 2 * S)
DEN = 1 << 72
B = F(1237, 3150)
K = F(185, 81)
KA, AA, UA, WA = K / (4 * B), F(67, 900) / B, F(1472, 14175) / B, F(64, 945) / B


def up(x):
    return F(-((-x.numerator * DEN) // x.denominator), DEN)


def quantized(x):
    return (2 * x.numerator * S + x.denominator) // (2 * x.denominator)


def product(a, e, b, f):
    # Absolute magnitude bounds a,b for the exact factors. Include the rounded product.
    return up(a * f + b * e + e * f + EPS)


def segment(lo, hi):
    # t = round(y/16) with y in [lo,hi], 0 <= t <= 1.
    right = min(F(1), hi / 16 + EPS)
    err = EPS
    for j in range(10, -1, -1):
        # Only coefficients of order three and above need rounding.
        err = up(err * right + EPS + (EPS if j >= 3 else 0))
    err = up(err + right**12 / factorial(12) + EPS)
    # Compare to exp(-y/16). Truncated positive series bounds exp from below.
    v = up(1 / sum((lo / 16) ** k / factorial(k) for k in range(9)))
    for _ in range(4):
        err = product(v, err, v, err)
        v = up(v * v)
    e2 = product(v, err, v, err)
    v2 = up(v * v)
    e3 = product(v, err, v2, e2)
    e4 = product(v2, e2, v2, e2)
    g = product(WA, EPS, hi, F(0)) + EPS
    ce = (
        product(KA, EPS, v, err)
        + product(AA, EPS, up(v * v2), e3)
        + product(UA + WA * hi, g, up(v2 * v2), e4)
    )
    pe = product(1 + 3 * hi, 0, up(v * v2), e3)
    fe = max(product(F(5, 8) + hi / 2, EPS, v2, e2), product(F(3, 8), 0, v2, e2))
    # Gain coefficient and feedback multiply, clipping on the negative tail.
    ce += KA * 2 * EPS
    pe += F(9, 8) * 2 * EPS
    fe += F(3, 4) * 2 * EPS + EPS
    event = fe + EPS
    boundary = (9 * ce + 27 * pe + 12 * event) / 64 + EPS
    ready = event + EPS
    return err, ce, pe, fe, boundary, ready


def validate():
    src = Path(__file__).with_name("erlang.hepta").read_bytes()
    digest = hashlib.sha256(src).hexdigest()
    if digest != "0a5bf2baf95f2b4240983832e099e18d8ecd263554e5e43d2bdb33b4c168ca39":
        raise ValueError("review the instruction sequence first")
    literals = {
        k: int(n)
        for k, n in re.findall(r'(\w+):u64 = const\(\) \{"value":(\d+)\}', src.decode())
    }
    assert [literals[k] for k in ["kq", "aq", "uq", "wq", "gain"]] == [
        quantized(v) for v in [KA, AA, UA, WA, F(7, 20)]
    ]
    coeff = (
        [literals["one"]] * 2
        + [literals["inv" + str(i)] for i in range(2, 11)]
        + [literals["h11"]]
    )
    assert coeff == [quantized(F(1, factorial(i))) for i in range(12)]
    assert all(a >= b for a, b in zip(coeff, coeff[1:]))
    assert max(KA, AA, UA, WA) < 2 and UA + 16 * WA < 4
    assert 49 * S * S + S // 2 < 2**64 and 2 * S * S + S < 2**64
    # e > 8/3 implies 3/e < 9/8 and the tail below is dominated by EPS.
    assert F(3, 8) * (F(3, 8) ** 32) < EPS
    assert F(1, 4) + F(3, 4) * (F(1, 4) + F(7, 20) * (9 * F(9, 8) + 3) / 16) < F(61, 80)
    rows = [segment(F(i, 16), F(i + 1, 16)) for i in range(256)]
    maxima = list(map(max, zip(*rows)))
    # Extra input half-unit if a real drive's shifted coordinate was rounded.
    state = max(maxima[-2:]) + EPS
    limit = state / (1 - F(61, 80))
    assert state < F(1, 100000) and limit < F(1, 20000)

    def upper_decimal(x):
        return -((-x.numerator * 10**12) // x.denominator) / 10**12

    return dict(
        source=digest,
        segments=len(rows),
        ep_bound=upper_decimal(EPS),
        upper={
            k: upper_decimal(e)
            for k, e in zip(
                ("exp_clipped", "call", "put", "hit", "boundary", "ready"),
                maxima,
                strict=True,
            )
        },
        one_step_with_rounded_input=upper_decimal(state),
        same_input_all_times=upper_decimal(limit),
    )


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
