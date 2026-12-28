"""Independent exact-arithmetic replay of all 849 feedback trees.

The verifier integrates over the 512 possible worlds upfront. The solver
uses prefix marginals instead. This file does not call its belief update,
Bellman oracle, loss, calibration or price-search routines for replay.
"""

import itertools
import json
import math
import unittest
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

import law_control

if not __debug__:
    raise RuntimeError("exact replay requires Python assertions enabled")

P = 100 ** 9
M = P * 100 ** 90
BITS = tuple(itertools.product([0, 1], repeat=4))


def bits(value):
    return BITS[value][::-1]


def work(mask):
    return sum(i * j for i, j in zip(bits(mask), (1, 2, 1, 2), strict=True))


@lru_cache(None)
def trees(mask):
    all_trees = [()]
    for j in range(4):
        child = mask | (1 << j)
        if mask != child and work(child) <= 4:
            branches = trees(child)
            all_trees.extend((j, a, b) for a, b in itertools.product(branches, repeat=2))
    return all_trees


def mask_for(tree, observations):
    if isinstance(tree, int):
        return tree
    mask = 0
    while tree:
        j, left, right = tree
        mask |= 1 << j
        tree = right if observations >> j & 1 else left
    return mask


def immutable(p):
    return tuple(immutable(v) for v in p) if isinstance(p, list) else p


@lru_cache(None)
def enumerate_exact(feedback, variant):
    accuracy = (50,) * 4 if variant == "no_signal" else (88, 91, 86, 89)
    if isinstance(variant, tuple):
        accuracy = variant
    price = 5 if variant == "expensive" else 1
    masks = [m for m in range(16) if work(m) <= 4]
    target = [0] * 16
    # Generate all potential observations before consulting any policy.
    bank = {(r, m): [0, 0, 0] for r in range(16) for m in masks}
    for z, t, r in itertools.product(range(2), range(16), range(16)):
        freq = ((82, 16, 76, 18), (20, 84, 22, 73))[z]
        weights = ((12, 8, 12, 8), (8, 12, 8, 12))[z]
        mass = (55, 45)[z]
        for i in range(4):
            mass *= freq[i] if bits(t)[i] else 100 - freq[i]
            mass *= 100 - accuracy[i] if bits(t ^ r)[i] else accuracy[i]
        target[t] += mass
        for m in masks:
            error = bits(t ^ (r & m))
            mismatches = (error[0] ^ error[2]) + (error[1] ^ error[3])
            units = 18 * any(error) + 6 * mismatches + price * work(m)
            units += sum(x * y for x, y in zip(error, weights, strict=True))
            assert 0 <= units <= 90
            val = bank[r, m]
            val[0] += mass * (103 ** units) * (100 ** (90 - units))
            val[1] += mass
            val[2] += mass * any(error)
    assert sum(target) == P
    out = {}
    for tree in trees(0) if feedback else masks:
        v = [0] * 20
        for r in range(16):
            m = mask_for(tree, r)
            moment, prob, errors = bank[r, m]
            v[0] += moment
            v[1 + (r & m)] += prob
            v[17] += prob * work(m)
            v[18] += errors
            v[19] += prob * (work(m) < 4)
        assert sum(v[1:17]) == P
        out[tree] = v
    return out, target


def replay(key, result, sensor=None):
    mode, case = key.split("/")
    variant = case if case in ("no_signal", "expensive") else "default"
    cap = F(case) if case.startswith("0.") else None
    pure, target = enumerate_exact(mode == "adaptive", sensor or variant)
    weights = [(F(str(part["weight"])), pure[immutable(part["policy"])])
               for part in result["mixture"]]
    total = sum(w for w, _ in weights)
    assert all(w > 0 for w, _ in weights) and abs(total - 1) < F(1, 10**12)
    # Decimal policy weights in the report define a normalized mixture.
    mixed = [sum(w * point[j] for w, point in weights) / total for j in range(20)]
    m = mixed[0] / M
    d = [(mixed[1 + i] - target[i]) / P for i in range(16)]
    h = sum(t * t for t in d)
    active = result["feasible"]
    lam = F(str(result["price"])) if active else F(1)
    assert lam >= 0
    # An exact supporting plane at the actual output law bounds every mixture.
    def tangent(row):
        dot = sum(x * (row[i + 1] - target[i]) for i, x in enumerate(d)) / P
        return (F(row[0], M) if active else 0) + lam * (2 * dot - h)

    lower = min(tangent(v) for v in pure.values())
    if active:
        assert cap is None or h <= cap
        lower -= lam * (cap or 0)
        assert abs(float(m) - result["moment"]) < 1.e-12
        assert abs(float(h) - result["mmd2"]) < 1.e-12
        assert abs(float(lower) - result["lower"]) < 1.e-12
        assert abs(math.log(float(m)) / (40 * math.log1p(.03)) - result["loss_ce"]) < 1.e-12
        for i, k in enumerate(("expected_work", "joint_error", "slack_probability")):
            assert abs(float(mixed[17 + i] / P) - result[k]) < 1.e-12
        assert 0 <= m - lower < F(1, 10**9)
    else:
        assert cap is not None and lower > cap and 0 <= h - lower < F(1, 10**12)
        assert abs(float(lower) - result["mmd2_lower"]) < 1.e-12
        assert abs(float(h) - result["mmd2_upper"]) < 1.e-12


    return m, lower


class ExactTest(unittest.TestCase):
    def test_joint_separation(self):
        rows, target = enumerate_exact(True, "default")
        self.assertEqual(len(rows), 849)
        best = min(sum((v[i + 1] - target[i]) ** 2 for i in range(16))
                   for v in rows.values())
        self.assertTrue(F("0.04922436") < F(best, P**2) < F("0.04922437"))
        self.assertEqual(len(enumerate_exact(False, "default")[0]), 13)

    def test_all_mixtures(self):
        frozen = json.loads(Path(__file__).with_name("law_results.json").read_text())
        trial = law_control.run()
        self.assertEqual(len(trial["results"]), 12)
        for k, entry in trial["results"].items():
            with self.subTest(case=k):
                replay(k, entry)
                replay(k, frozen["results"][k])
                self.assertEqual(entry["feasible"], frozen["results"][k]["feasible"])

    def test_reserve_and_invalid_inputs(self):
        for kwargs in [dict(budget=0), dict(fee=-1), dict(accuracy=[1.1] * 4)]:
            with self.assertRaises(ValueError):
                law_control.Model(**kwargs)
        model = law_control.Model(budget=1)
        self.assertEqual(law_control.solve(model, True)["expected_work"], 0.)
        with self.assertRaises(ValueError):
            law_control.solve(model, True, -.01)


if __name__ == "__main__":
    unittest.main()
