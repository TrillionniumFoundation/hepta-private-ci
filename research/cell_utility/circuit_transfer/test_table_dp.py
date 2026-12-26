from itertools import product
import unittest

import numpy as np

from table_dp import INF, SPLITS, aggregate, execute, solve, validate


def brute(table, split, penalty, pending=tuple(range(6)), seen=()):
    # Small history recursion independent of the subset sufficient statistics.
    if not pending:
        return penalty*len(table), len(table)
    choices = []
    if seen and any(table[0, j] < INF for j in seen):
        correct = int(sum(row[list(seen)].min() == row.min() for row in table))
        choices.append((penalty*correct, correct))
    for i in pending:
        tags = [1 if v == INF else (3 if split is not None and v > split else 2)
                for v in table[:, i]]
        subs = [brute(table[np.array(tags) == k], split, penalty,
                      tuple(t for t in pending if t != i), seen+(i,)) for k in set(tags)]
        choices.append((sum(t[0] for t in subs)-len(table), sum(t[1] for t in subs)))
    return max(choices)


class Contingent(unittest.TestCase):
    def setUp(self):
        self.prices = np.array([[60, INF, INF, INF, INF, 95], [INF]*6,
                                [90, INF, 130, 200, 30, 30], [100, 75, INF, 60, 75, 80]])

    def test_exact(self):
        for cut, penalty in product((None, 100), (10, 50)):
            tree = solve(aggregate(self.prices, cut), cut, penalty)
            self.assertEqual((tree.net, tree.hits), brute(self.prices, cut, penalty))
            _, ok, count, _ = execute(tree, self.prices)
            self.assertEqual(tree.net, int(sum(ok)*penalty - sum(count)))

    def test_additive(self):
        for c in SPLITS:
            left, right = aggregate(self.prices[:2], c), aggregate(self.prices[2:], c)
            self.assertTrue(np.array_equal(left + right, aggregate(self.prices, c)))
            self.assertTrue(np.array_equal(left, aggregate(self.prices, c)-right))

    def test_all_paths(self):
        for cut in (None, 150):
            tree = solve(aggregate(self.prices, cut), cut, 10)
            record = validate(tree)
            self.assertEqual(sum(record["depth_counts"]), (tree.radix-1)**6)
            self.assertLessEqual(record["nodes"], record["reached"])

    def test_check_mass(self):
        s = aggregate(self.prices, None)
        s[0, 0] += 1
        with self.assertRaisesRegex(ValueError, "branch"):
            solve(s, None, 10)

    def test_no_empty_stop(self):
        tree = solve(aggregate(self.prices, None), None, 10)
        tree.action[0] = 6
        with self.assertRaisesRegex(ValueError, "unjustified"):
            validate(tree)

    def test_unseen(self):
        tree = solve(aggregate(self.prices[1:2], None), None, 10)
        _, _, count, _ = execute(tree, self.prices)
        self.assertTrue((count == 6).all())


if __name__ == "__main__":
    unittest.main()
