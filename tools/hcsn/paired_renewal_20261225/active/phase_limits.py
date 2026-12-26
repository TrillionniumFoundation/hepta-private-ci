"""All stronger intensities: interval Bernstein witnesses for the two phase directions."""

import hashlib
import math
import json
from pathlib import Path
from mpmath import iv

from phase_stability import certify_witnesses, outward

iv.dps = 60
I = iv.mpf
SCALE = 10**6


def add(*items):
    w = [I(0)] * max(map(len, items))
    for row in items:
        for i, x in enumerate(row):
            w[i] = w[i] + x
    return w


def mul(x, y):
    z = [I(0)] * (len(x) + len(y) - 1)
    for i, a in enumerate(x):
        for j, b in enumerate(y):
            z[i + j] = z[i + j] + a * b
    return z


def matrix(X, Y):
    return [
        [add(*(mul(X[i][k], Y[k][j]) for k in range(2))) for j in range(2)]
        for i in range(2)
    ]


def verify(sign, cut, levels, reflect):
    assert sign in (-1, 1) and 0 < cut < SCALE
    speeds = levels + ([SCALE - k for k in levels] if reflect else [])
    assert all(0 < x < 963000 for x in speeds)
    w = [2 * iv.pi * v / SCALE for v in speeds]
    end = sign * I(cut) / SCALE
    r = [end, sign - end]
    matrix_product = [[[I(1)], [I(0)]], [[I(0)], [I(1)]]]
    diagonal = [I(1)]
    lower = []
    determinant = [I(1)]
    n = len(levels)
    for j in range(n):
        v, a, b = w[j], w[j - 1], w[j - 2]
        t = iv.cos(v + a + b)
        delta = t - iv.cos(a + b)
        D = add([I(1)], mul(r, [(iv.cos(v) + iv.cos(v + a) + t) / 3]))
        B = mul(r, [(iv.cos(v + a) - iv.cos(a) + delta) / 3])
        F = mul(r, [delta / 3])
        A = [[[-u for u in B], [-u for u in F]], [D, [I(0)]]]
        matrix_product = matrix(A, matrix_product)
        assert D[0] > 0 and sum(D) > 0
        lower.append(min(outward(D[0])[0], outward(sum(D))[0]))
        diagonal = mul(diagonal, D)
        determinant = mul(determinant, F)
    coeff = add(diagonal, matrix_product[0][0], matrix_product[1][1], determinant)
    assert len(coeff) == n + 1
    beta = [
        sum(coeff[i] * math.comb(k, i) / math.comb(n, i) for i in range(k + 1))
        for k in range(n + 1)
    ]
    if not all(t < 0 for t in beta):
        raise ArithmeticError([outward(t) for t in beta])
    return dict(
        sign=sign,
        threshold_millionths=cut,
        period=speeds,
        degree=n,
        diagonal_lower=min(lower),
        bernstein=[outward(t) for t in beta],
        polynomial_at_start=outward(coeff[0]),
        polynomial_at_end=outward(sum(coeff)),
    )


def run():
    assert certify_witnesses()["limit"][0] > 0.963
    return dict(
        scale=SCALE,
        positive=verify(1, 897015, [96935, 52500, 412814], True),
        negative=verify(
            -1, 948154, [723860, 226440, 6334, 849998, 116687, 353937, 10541], False
        ),
        source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))
