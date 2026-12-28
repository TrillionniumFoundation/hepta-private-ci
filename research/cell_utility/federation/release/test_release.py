from itertools import product
from math import sqrt
import unittest

import numpy as np

from prefix import root
from ..blocks import WIDTH, solve_heads, stats
from .schedules import (EPS, EXPIRE, N, REPEATS, bound, composition, disclosure, distance,
                        entropy, rank, schedules)
from .study import clipped, readouts


class AggregateTests(unittest.TestCase):
    def setUp(self):
        keys = [f"{i:08x}" for i in range(N)]
        self.plans = list(schedules(sorted(keys, key=lambda key: root(["release-v1", key]))))

    def test_fixed_survivors_and_sensitivity(self):
        data = np.random.default_rng(24122713).normal(size=(N, 19))
        data[0] = 0
        clipped_rows, _ = clipped(data, 2.)
        self.assertTrue(np.all(np.linalg.norm(clipped_rows, axis=1) <= 2 + 1e-13))
        for plan in self.plans:
            a = plan.matrix()
            out = a @ clipped_rows
            np.testing.assert_allclose(out[list(plan.final)].sum(axis=0),
                                       clipped_rows[EXPIRE:].sum(axis=0), atol=1e-12)
            for i in range(N):
                other = clipped_rows.copy()
                other[i] = 0
                self.assertLessEqual(np.linalg.norm(out - a @ other),
                                     2 * sqrt(a.sum(axis=0).max()) + 1e-12)

    def test_individual_recovery_and_known_difference(self):
        a = self.plans[0].matrix()
        x = np.random.default_rng(24122714).integers(100, size=(N, 31))
        snapshots = a @ x
        np.testing.assert_array_equal(snapshots[:-1] - snapshots[1:], x[:EXPIRE])
        self.assertEqual(disclosure(a)["linear_singletons"], EXPIRE)
        self.assertEqual(disclosure(self.plans[1].matrix()), disclosure(self.plans[-2].matrix()))

    def test_rational_rank_linear_criterion(self):
        a = np.asarray([[1, 1, 1, 1], [1, 0, 0, 1], [0, 1, 0, 0]])
        r = rank(a)
        self.assertEqual(r, 3)
        count = sum(rank(np.delete(a, i, axis=1)) < r for i in range(a.shape[1]))
        self.assertEqual(disclosure(a)["linear_singletons"], count)
        self.assertEqual(count, 2)
        with self.assertRaisesRegex(ValueError, "dependent"):
            disclosure(np.asarray([[1, 0, 1], [0, 1, 1]]))

    def test_entropy_matches_exhaustive_distribution(self):
        a = np.asarray([[1, 1, 1, 0], [0, 0, 1, 0]])
        labels = np.asarray([a @ bits for bits in product(range(2), repeat=4)])
        histogram = np.unique(labels, axis=0, return_counts=True)[1] / len(labels)
        self.assertAlmostEqual(disclosure(a)["transcript_bits"], float(-histogram @ np.log2(histogram)))
        self.assertAlmostEqual(disclosure(a)["mean_slot_bits"], 0.5)
        self.assertEqual(entropy(0), 0.)

    def test_composition_includes_all_draws(self):
        result = composition(len(self.plans))
        for eps in EPS:
            self.assertAlmostEqual(bound(distance(eps)), eps)
            repeated = result["epsilon_32_repeats"][str(eps)]
            self.assertAlmostEqual(repeated, bound(sqrt(REPEATS) * distance(eps)))
            self.assertGreater(result["epsilon_grid"], repeated)

    def test_noiseless_readout_matches_ridge(self):
        records = [("slot", j, (0,) * 64, j) for j in range(3)]
        block = stats(records)
        values, counts = readouts(block.reshape(3 * WIDTH), 0)
        for name, heads in values.items():
            self.assertEqual(heads, solve_heads(block))
            self.assertEqual(counts[name], 0)
