"""Exact lower bound for each fixed sensor in the 3,216-member training family."""

import itertools
import json
import math
import unittest
from fractions import Fraction as F
from pathlib import Path

import train_law
from test_law_control import M, P, bits, enumerate_exact, replay, work


def tangent(cut):
    """Any rational vector is valid here. It need not be an attainable law."""
    _, q = enumerate_exact(False, "default")
    lam = F(str(cut["price"]))
    d = [F(str(x)) for x in cut["direction"]]
    assert lam >= 0 and len(d) == 16
    const = -lam * (F(".03") + sum(x * (x + F(2 * t, P))
                                   for x, t in zip(d, q, strict=True)))
    coeff = [2 * lam * x for x in d]
    den = math.lcm(*(x.denominator for x in coeff))
    scale = [int(den * x) * (M // P) for x in coeff]
    return den, const, scale


def terms():
    # The prior has five percentage factors. For each queried head include
    # the observation probability, and for each untouched head integrate it.
    prior, numerators = [], []
    for z, t in itertools.product(range(2), range(16)):
        row = ((82, 16, 76, 18), (20, 84, 22, 73))[z]
        weight = ((12, 8, 12, 8), (8, 12, 8, 12))[z]
        u = (55, 45)[z]
        for i, bit in enumerate(bits(t)):
            u *= row[i] if bit else 100 - row[i]
        prior.append(u)
        by_word = []
        for y in range(16):
            e = bits(t ^ y)
            n = 18 * any(e) + 6 * ((e[0] ^ e[2]) + (e[1] ^ e[3]))
            n += sum(a * b for a, b in zip(e, weight, strict=True))
            by_word.append(n)
        numerators.append(by_word)
    prepared = {}
    for m in range(15, -1, -1):
        if work(m) > 4:
            continue
        choices = [m | b for b in (1, 2, 4, 8) if not m & b and work(m | b) <= 4]
        for y in range(16):
            if y & ~m:
                continue
            factors = {}
            for k, p in enumerate(prior):
                exponent = numerators[k][y] + work(m)
                key = ((k ^ y) & m)
                pm, mm = factors.get(key, (0, 0))
                factors[key] = pm + p, mm + p * 103 ** exponent * 100 ** (90 - exponent)
            legs = [(c, y | (c ^ m)) for c in choices]
            prepared[m, y] = (legs, tuple(factors.items()))
    return prepared


def check_grid(output):
    """Multiply out the terminal costs, then minimize each linear price."""
    best = output["best"]
    upper, _ = replay("adaptive/0.03", best["solution"], tuple(best["accuracy_pct"]))
    planes = [tangent(c) for c in output["cuts"]]
    leaves = terms()
    lower = upper
    ng = 0
    for a in itertools.product(range(80, 97), repeat=4):
        if sum(a) != 354:
            continue
        ng += 1
        # Probability products have common denominator 100^4.
        weights = {(0, 0): 100**4}
        for i, ai in enumerate(a):
            b = 1 << i
            for (m, y), w in list(weights.items()):
                weights[m | b, y] = (w // 100) * ai
                weights[m | b, y | b] = (w // 100) * (100 - ai)
        rows = []
        for (m, y), (legs, factors) in leaves.items():
            p = v = 0
            for diff, (prior, moment) in factors:
                u = weights[m, diff]
                p += u * prior
                v += u * moment
            rows.append((m, y, p, v, legs))
        for den, const, scales in planes:
            dp = {}
            for m, y, p, v, legs in rows:
                score = den * v + scales[y] * p
                for m2, y2 in legs:
                    score = min(score, dp[m2, y] + dp[m2, y2])
                dp[m, y] = score
            bound = F(dp[0, 0], M * den) + const
            if bound >= upper - F(1, 10**9):
                lower = min(lower, bound)
                break
        else:
            raise AssertionError(f"gap at generator {a}")
    assert ng == output["generators"] == 3216
    assert 0 <= upper - lower <= F(1, 10**9)
    return lower, upper


class TrainingTest(unittest.TestCase):
    def test_grid_and_updates(self):
        frozen = json.loads(Path(__file__).with_name("train_law_results.json").read_text())
        before = F(100)
        prev = None
        for step in frozen["steps"]:
            key = tuple(step["accuracy_pct"])
            self.assertEqual(sum(key), 354)
            self.assertTrue(all(80 <= x <= 96 for x in key))
            if prev:
                delta = sorted(a - b for a, b in zip(key, prev, strict=True))
                self.assertEqual(delta, [-1, 0, 0, 1])
            m, bound = replay("adaptive/0.03", step["solution"], key)
            self.assertLess(m, before)
            prev, before = key, bound
        lo, hi = check_grid(frozen["grid"])
        self.assertLess(hi - lo, F(1, 10**9))
        self.assertLessEqual(abs(float(lo) - frozen["grid"]["lower"]), 1.e-9)

    def test_rerun_and_derivative(self):
        result = train_law.train()
        self.assertEqual(len(result["steps"]), 10)
        self.assertEqual(result["grid"]["best"]["accuracy_pct"], (89, 96, 89, 80))
        for phase in ("initial_gradient", "final_gradient"):
            self.assertLess(result[phase]["max_abs_error"], 2.e-6)
            self.assertGreater(result[phase]["max_error_if_price_omitted"], .05)


if __name__ == "__main__":
    unittest.main()
