"""Pure Python checks, independent of the HIA compiler and upstream evidence."""
from fractions import Fraction
from pathlib import Path
import unittest

import numpy as np

from check_native import oracle
from drift import distance
from guard import Decision, I64_MAX, SCALE, bounds, decide, source
from support import RankIndex


class GuardTests(unittest.TestCase):
    def test_source(self):
        self.assertEqual(Path(__file__).with_name("choose.hepta").read_bytes(), source())

    def test_costs(self):
        def fail(live):
            self.fail(f"unexpected query {live}")

        with self.assertRaises(ValueError):
            decide(oracle, 1, 2, 0, 15, [0]*4, fail)
        self.assertEqual(decide(oracle, 8, 7, 2, 15, [0]*4, fail),
                         Decision(0, 0, False, 7, 1))
        self.assertEqual(decide(oracle, I64_MAX, I64_MAX, I64_MAX, 15, [1]*4, fail),
                         Decision(0, 0, False, I64_MAX, 0))
        self.assertEqual(decide(oracle, 6, 3, 1, 5, [1]*4,
                                lambda _: ([0, 0, 9, 1, 9], [0]*5)),
                         Decision(5, 3, True, 2, 4))
        self.assertEqual(decide(oracle, 6, 3, 1, 5, [1]*4,
                                lambda _: ([0, 1, 9, 1, 9], [1]*5)),
                         Decision(5, 0, True, 4, 2))

    def test_outward(self):
        for x in (-.1, -.2, .3, 2**-55, 2**30 + .25):
            y = 2**-43
            upper, *lower = bounds([x]*5, [y]*5)
            self.assertGreaterEqual(Fraction(upper, SCALE), Fraction(x)+Fraction(y))
            self.assertLessEqual(Fraction(lower[0], SCALE), Fraction(x)-Fraction(y))
            self.assertEqual(lower, [lower[0]]*4)
        self.assertEqual(decide(oracle, 3, 1, 1, 15, [1]*4,
                                lambda _: ([0, 1/SCALE, 1/SCALE, 0, 0], [0]*5)),
                         Decision(15, 1, True, 2, 1))

    def test_ks_with_ties(self):
        rng = np.random.default_rng(99)
        for _ in range(64):
            x = rng.integers(0, 20, (128, 4))
            y = rng.integers(0, 20, (32, 4))
            exact = max(abs((x <= k).sum(0)-4*(y <= k).sum(0)).max() for k in range(20))
            self.assertEqual(distance(np.sort(x, axis=0), y), exact)

    def test_bitset(self):
        rng = np.random.default_rng(10)
        ref = rng.integers(0, 8, (64, 60))
        query = np.vstack([ref[:4], rng.integers(-1, 9, (80, 60))])
        index = RankIndex(ref)
        truth = index.distances(query)
        for radius in (0, 20, 45, 64):
            index.compile(radius)
            np.testing.assert_array_equal(index.query(query), truth <= radius)


if __name__ == "__main__":
    unittest.main()
