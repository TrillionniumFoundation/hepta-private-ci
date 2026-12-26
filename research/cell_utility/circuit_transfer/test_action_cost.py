from itertools import product
import unittest

import numpy as np

from action_cost import F, COSTS, choose, evaluate, kind, loss, outputs, threshold_point
from test_history_cells import sample


class Costs(unittest.TestCase):
    def test_ties(self):
        x = np.eye(3)
        w = np.array([[1, 1, 1], [2, 0, 2], [3, 4, 4]])
        g, p = outputs(x, w)
        self.assertEqual(np.where(g > 0, p, 0).tolist(), [0, 0, 1])

    def test_sweep(self):
        mass = [F(i, 10) for i in (1, 2, 3, 4)]
        g = [0, 1, 1, 2]
        w = [1, 1, 2, 1]
        for truth in product(range(3), repeat=4):
            for c in COSTS:
                oracle = []
                for cutoff in (0, 1, 2):
                    decisions = [p if y > cutoff else 0 for y, p in zip(g, w)]
                    values = [F(0)]*5
                    for y, p, m in zip(truth, decisions, mass):
                        values[kind(y, p)] += m
                    oracle.append((loss(values, c), sum(x != 0 for x in decisions), cutoff))
                self.assertEqual(choose(g, w, truth, mass, c), min(oracle))

    def test_order(self):
        rows = [sample((), y=x) for x in [0, 1, 2, 1, 0, 2]]
        obs = evaluate(rows, {"a": 0}, [[4, 1, 2], [0, 5, 3], []], [0, 1, 0, 1, 1, 2])
        self.assertEqual(obs[0], [1, 1, 0, 3, 1])
        self.assertEqual(obs[1], [3, 1, 1])

    def test_switch(self):
        base = [None, None, [["0", "1/2", "0", "1/2", "0"]]]
        full = [None, None, [["1/4", "0", "0", "3/4", "0"]]]
        self.assertEqual(threshold_point(base, full), ["-1/4", "1/4", "1"])
        self.assertEqual(threshold_point(base, base), ["0", "0", None])


if __name__ == "__main__":
    unittest.main()
