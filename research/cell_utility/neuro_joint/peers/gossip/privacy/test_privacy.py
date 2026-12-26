from fractions import Fraction
import json
import math
from pathlib import Path
from unittest import TestCase

import numpy as np

from ..formation.choose import BOUNDARY, N, K
from .optimize import FALLBACK, scalar, select
from .release import DRAWS, SCALE, merge, query, sensitivity, simulate, task_loss


class PrivacyTests(TestCase):
    def test_full_task_replacement_including_length_change(self):
        empty = (np.empty((0, K)), np.empty(0, dtype=int))
        short = (np.zeros((1, K)), np.zeros(1, dtype=int))
        long = (np.ones((127, K)), np.zeros(127, dtype=int))
        left = [[empty] * N for _ in range(BOUNDARY)]
        right = [batch.copy() for batch in left]
        left[4][2] = short
        right[4][2] = long
        for cap in (3, 6):
            a, _ = query(left, cap)
            b, _ = query(right, cap)
            self.assertLessEqual(int(np.abs(a - b).sum()), sensitivity(cap))
            np.testing.assert_array_equal(np.delete(a, 2, 0), np.delete(b, 2, 0))
            for x, y in (short, long, empty):
                v, _ = task_loss(x, y, cap)
                self.assertEqual(sum(abs(u - Fraction(1, 2)) for u in v), cap)
                self.assertTrue(all(0 <= u <= 1 for u in v))
        self.assertRaises(ValueError, query, left[:-1], 3)

    def test_saturated_discrete_likelihoods_with_exact_rationals(self):
        # Tiny bounded output domain including both collapsed tails.
        d = 3
        epsilon = Fraction(1, 8)
        q = d / (d + epsilon)
        def mass(x, z):
            if z == 0:
                return q**x / (1 + q)
            if z == 7:
                return q**(7 - x) / (1 + q)
            return (1 - q) * q**abs(z - x) / (1 + q)
        for x in range(8):
            self.assertEqual(sum(mass(x, z) for z in range(8)), 1)
            for y in range(8):
                if abs(x - y) <= d:
                    for z in range(8):
                        self.assertLessEqual(mass(x, z) / mass(y, z), q**(-d))
        self.assertLess(math.log(float(q**(-d))), float(epsilon))

    def test_averaging_after_saturation_and_scalar_equivalence(self):
        q = np.full((N, K), SCALE // 2)
        a = simulate(q, 3, 1 / 8, 2, draws=33)
        self.assertTrue(np.any(a == 0) and np.any(a == SCALE))
        a[0] = 0
        a[0, 1, :, :2] = [1, 3]
        result = merge(a)
        np.testing.assert_array_equal(result[0, 0, :2], [0, 2])
        self.assertEqual(result[0, 0].nbytes, 24)
        chosen, _ = select(result)
        self.assertEqual(chosen[0], FALLBACK)
        self.assertEqual(chosen.tolist(), [scalar(row, wire=True) for row in result])
        self.assertRaises(ValueError, merge, a.astype(np.int64))

    def test_composition_and_registered_sweep(self):
        doc = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(len(doc["simulations"]), 24)
        for r in doc["simulations"]:
            self.assertLessEqual(r["likelihood_log_bound"], r["epsilon"])
            self.assertEqual(r["all_eight_epsilon"], r["epsilon"] * N)
            self.assertLessEqual(r["selection_bytes"] + doc["audit"]["direct_bytes"], 45080)
            self.assertEqual(sum(r["source_crossings"].values()) + r["fallback"], DRAWS)
        self.assertEqual(doc["settings"]["6"]["trimmed"], 0)
        self.assertEqual(doc["settings"]["6"]["no_noise_index"], doc["audit"]["index"])
