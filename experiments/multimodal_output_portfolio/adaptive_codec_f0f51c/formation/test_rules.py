import unittest

import numpy as np

from encoder import (
    ALL,
    FINISH,
    PRICE,
    PRICES,
    SCALE,
    Code,
    all_kinds,
    decide,
    partitions,
    projection,
)
from market import Market, by_person, counts, judge, policies, rescore, smooth
from validate_rules import train


class Partitions(unittest.TestCase):
    def test_all(self):
        rows, _, counts = partitions()
        self.assertEqual(
            np.bincount(counts).tolist(), [0, 1, 127, 966, 1701, 1050, 266, 28, 1]
        )
        for i in range(8):
            blocks = projection(i)
            self.assertIn(blocks, rows)
            self.assertEqual(len(blocks), 2 ** i.bit_count())
        for w, keys, choices in [
            (0, (1, 254), (1, 2)),
            (1, (3, 253), (1, 2)),
            (2, (1, 2), (1, 2)),
            (1, (3, 252), (0, 1)),
            (3, (ALL,), (82,)),
        ]:
            with self.assertRaises(ValueError):
                Code(w, keys, choices)

    def test_information(self):
        def refused():
            raise ArithmeticError("unauthorized read")

        self.assertEqual(FINISH.execute(refused), 0)
        case = Code(1, (105, 150), (2, 3))
        restored = policies([case.record()])[0]
        self.assertEqual(case, restored)
        for k in range(8):
            self.assertEqual(case.execute(lambda z=k: z), 2 + (k.bit_count() % 2))
        with self.assertRaises(ValueError):
            case.decode(2)

    def test_computed_rule(self):
        # Two complementary groups based on all three bits; raw subsets need 3.
        x = np.zeros((8, 82))
        for i in range(8):
            x[i, 1 + i.bit_count() % 2] = 1 / 64
        plans, _ = all_kinds(x, PRICE)
        self.assertEqual((plans["sensor"][1].width, plans["flex"][1].width), (3, 1))
        self.assertEqual(plans["flex"][0] - plans["sensor"][0], 2 * int(PRICE * SCALE))
        self.assertEqual(plans["flex"][1].blocks, (105, 150))

    def test_price_and_rounding(self):
        g = np.random.default_rng(2345)
        for _ in range(20):
            x = g.normal(0, 0.00003, (8, 82))
            plans, sol = all_kinds(x, PRICE)
            width = [decide(sol, "flex", p)[1].width for p in PRICES]
            self.assertEqual(sorted(width, reverse=True), width)
            for objective, program in plans.values():
                route = [program.execute(lambda i=i: i) for i in range(8)]
                exact = x[np.arange(8), route].sum() - program.width * PRICE
                self.assertLessEqual(abs(objective / SCALE - exact), 4 / SCALE + 1e-15)

    def test_conditional(self):
        # Same exogenous cells under either action. The objective must square
        # the conditional mean, rather than averaging the squares of outcomes.
        r = np.tile([0.0, 0.2], 32)
        data = Market(
            np.tile([1, 2], 32),
            np.repeat(np.arange(4), 16),
            np.tile(np.repeat(np.arange(8), 2), 4),
            np.tile(r[:, None], (1, 82)),
        )
        plan = (FINISH,) * 4
        result = judge(data, plan)
        self.assertAlmostEqual(result["J"], 0.09)
        self.assertAlmostEqual(result["mean_square_minus_correct"], 0.01)
        parts = by_person(data, plan)
        np.testing.assert_allclose(
            rescore(parts, np.array([[0.5, 0.5], [0.0, 1.0], [1.0, 0.0]])),
            [0.09, 0.16, 0.0],
            atol=1e-15,
        )
        self.assertEqual(train(data, 0)["flex"], plan)
        p, s = counts(data)
        for tau in (0.0, 8.0):
            _, values = smooth(p, s, tau)
            np.testing.assert_allclose(values, 0.1, rtol=0, atol=1e-15)


if __name__ == "__main__":
    unittest.main()
