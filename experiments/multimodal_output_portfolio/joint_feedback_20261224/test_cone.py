"""Audit fixed point cross products, ratios and recursion with unrelated calculations."""
from fractions import Fraction as Q
import math
import numpy as np
from cone_prices import product_floor, lang, physical, DEN, F, S
from resource_opt import require
from switching import linear
from verify_cone import bottom


def run():
    rng = np.random.default_rng(1226)
    a = rng.integers(-2*F, 2*F+1, 65536)
    b = rng.integers(-4*F, 4*F+1, 65536)
    a[:4], b[:4] = [2*F, -2*F, 2*F-1, -2*F+1], [4*F, 4*F, -4*F+1, 4*F-1]
    z = product_floor(a, b)
    require(z.tolist() == [(u*v)//(1 << 52) for u, v in zip(a.tolist(), b.tolist())], "signed floor")
    for u, v, t in rng.uniform(.0001, 1., (1024, 3)):
        require(lang(u, v, t.as_integer_ratio()) == math.floor(S*(1-Q(v)/Q(u))/Q(t)), "ratio")
    x = rng.uniform(-2., 2., (10, 8, 4, 64))
    r = physical(x)
    for i, row in enumerate(x):
        raw = [list(map(Q, q.flatten())) for q in row]
        for j in range(8):
            target = sum(u*(v-u) for u, v in zip(raw[0], raw[j]))
            d = DEN*target-int(r[i, j])
            require(0 <= d <= 5*256, "integer residual enclosure")
    for _ in range(256):
        p = rng.integers(-(1 << 38), 1 << 38, (8, 8))
        require(bottom(p.tolist(), 0) == linear(p.ravel().astype(float), False), "integer tree")
    print("product, ratio, residual, tree", len(z), 1024, 80, 256)


if __name__ == "__main__":
    run()
