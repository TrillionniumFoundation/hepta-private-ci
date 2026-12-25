"""Small-box exhaustive checks and an independent conditional recursion."""
from itertools import product
import math

import numpy as np

from terminal_math import Market, Surface, FEE, SRC, root
from risk_value import evaluate


def instance(seed, tied=False):
    rng = np.random.default_rng(seed)
    n = 3
    law = rng.uniform(.1, 1., (n, 9, 5))
    law /= law.sum(-1, keepdims=True)
    q = rng.uniform(.85, .99, (n, 73, 4))
    if tied:
        q.fill(1.)
    heads = []
    for k in (1,2,3):
        lo, hi = (-32767,32767) if k == 2 else (0,255)
        a = rng.integers(lo+1, hi, (n,17,1))
        a[:, 0] = lo+1
        a[:, 1] = hi-1
        target = rng.integers(lo, hi+1, (n,1))
        h = Surface(k, a-target[:,None], target, lo, hi)
        h.update(q, np.zeros(1, np.int64), False)
        heads.append(h)
    return Market(law, q, heads)


def test_paths():
    for i in range(73):
        expected = [0]*4
        if i:
            j = i-1 if i < 9 else (i-1)//8-1
            expected[j//2] = -1
            if i > 8:
                u = (i-1)%8
                expected[u//2] = 1+2*j+u%2
        assert expected == SRC[i].tolist()
    assert all(set(SRC[:, m]) == set(range(-1,17)) for m in range(4))


def test_exhaustive():
    for seed in range(9):
        market = instance(seed, seed % 3 == 0)
        values = []
        for amounts in product((-1,0,1), repeat=3):
            x = tuple(np.array([v], np.int64) for v in amounts)
            q = market.apply(x)[0]
            clipped, changes = market.apply(x, True)
            assert np.array_equal(q, clipped) and not sum(changes)
            values.append(q)
        shifted = (np.array([10], np.int64),)*3
        assert min(market.apply(shifted, True)[1]) > 0
        for name in ("fixed","budget"):
            x, report = market.solve(name)
            points = [root(q, market.law, name) for q in values]
            truth = max(z for z, _ in points)
            assert report["lower"]-1.e-12 <= truth <= report["upper"]+1.e-12
            assert abs(root(market.apply(x)[0], market.law, name)[0]-report["lower"]) < 1.e-13
            v, p = points[0]
            for q, (w, _) in zip(values, points):
                assert w-v <= (p*(q-values[0])).sum()+1.e-13
            q = values[0]
            r = q.sum(2)/8.+q.min(2)/2.-FEE
            z = [math.exp(-evaluate(a, b, name)[0]) for a,b in zip(market.law,r)]
            assert abs(v+math.log(sum(z)/len(z))) < 1.e-12


def test_price():
    m = instance(663)
    rng = np.random.default_rng(22)
    q = rng.uniform(.01,.99,m.base.shape)
    d = rng.normal(size=q.shape)
    t = 1.e-6
    for mode in ("fixed","budget"):
        a = root(q+t*d, m.law, mode)[0]
        b = root(q-t*d, m.law, mode)[0]
        p = root(q, m.law, mode)[1]
        assert abs((p*d).sum()-(a-b)/(2*t)) < 3.e-10


if __name__ == "__main__":
    test_paths()
    test_price()
    test_exhaustive()
    print("73 paths, 486 integer portfolios, 18 dual bounds, centered prices and direct recursion passed")
