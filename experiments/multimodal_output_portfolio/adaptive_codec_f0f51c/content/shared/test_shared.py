import unittest

import numpy as np

from backward import learn, tail
from portfolio import (
    BUDGETS,
    COST,
    IV,
    MASK,
    MENU,
    Set,
    columns,
    endpoints,
    interaction,
)


class Shared(unittest.TestCase):
    def test_full_menu(self):
        self.assertEqual(len(MENU), 114)
        self.assertEqual(sum(1 + int(a.mask == 3) for a in MENU), 195)
        self.assertEqual([len(columns(b)) for b in BUDGETS], [21, 29, 66, 114])
        g = np.random.default_rng(78)
        q = g.random((10, 3, 4))
        rewards = endpoints(q)
        for j, a in enumerate(MENU):
            self.assertTrue(all(t == 0 or (t & a.mask) for t in a.source))
            debit = (
                2 * (a.mask & 1)
                + 4 * ((a.mask >> 1) & 1)
                + sum(i != 0 for i in a.source)
            )
            self.assertEqual(debit, a.cost)
            for k, row in enumerate(q):
                r = [row[s, i] for i, s in enumerate(a.source)]
                v = sum(r) / 8 + min(r) / 2 - debit / 128
                self.assertAlmostEqual(np.exp(-4 * v), rewards[k, j], places=14)
        interaction(q)

    def test_complement(self):
        q = np.array(
            [[[0.8, 0.4, 0.8, 0.4], [0.8, 0.4, 0.8, 0.4], [0.8, 0.6, 0.8, 0.6]]]
        )
        c, win = interaction(q)
        self.assertAlmostEqual(c[0], 0.1, places=14)
        self.assertTrue(win[0])
        self.assertNotIn(IV, columns(5))
        self.assertIn(IV, columns(6))

    def test_events(self):
        root = np.array([[1.0], [2.0]])
        first = np.array([[3.0], [4.0]])
        b = np.array([[5.0], [6.0]])

        def one(z):
            np.testing.assert_array_equal(z, np.column_stack([root, first]))
            val = np.zeros((2, 117))
            val[0, 116] = 1
            return val

        def two(z):
            np.testing.assert_array_equal(z, np.array([[1.0, 5.0, 3.0]]))
            return np.zeros((1, 114))

        def other(index):
            np.testing.assert_array_equal(index, [True, False])
            return b[index]

        result = tail(one, two, root, 2, first, other, 10)
        np.testing.assert_array_equal(MASK[result], [3, 2])

        def deny(_):
            self.fail("unauthorized observation")

        res = tail(one, two, root, 2, first, deny, 5)
        np.testing.assert_array_equal(MASK[res], [2, 2])

    def test_known_solution(self):
        group = np.repeat(np.arange(1, 13), 8)
        n = len(group)
        x = np.zeros((n, 3, 1))
        x[:, 1, 0] = np.tile(np.repeat([-1.0, 1.0], 4), 12)
        x[:, 2, 0] = np.tile([-1.0, 1.0], n // 2)
        d = np.zeros((n, 114)) - 0.3
        d[:, 0] = 0
        # Both signals needed. The first observed sign alone leaves a tie.
        candidates = np.flatnonzero((MASK == 3) & (COST == 10))[:4]
        labels = np.array([[-1, -1], [-1, 1], [1, -1], [1, 1]])
        d[:, candidates] = 0.16 * (x[:, 1:, 0] @ labels.T) - 0.1
        model = learn(Set(x, d, group))
        for b in BUDGETS:
            j, g = model.execute(x, b)
            if b < 10:
                np.testing.assert_array_equal(j, np.zeros(n))
            else:
                self.assertTrue(np.all(g == 1))
                np.testing.assert_array_equal(j, d.argmax(1))
                self.assertTrue(np.all(COST[j] == 10))
                self.assertTrue(np.all(model.plan(x[:, 0], b, False) == 0))


if __name__ == "__main__":
    unittest.main()
