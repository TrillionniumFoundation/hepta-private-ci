from fractions import Fraction as Q
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from curve_trial import crossings
from edit_pack import Compiled
from fit_path import train
from hidden_edit import start
from speed_trial import digest


class Path(unittest.TestCase):
    def test_first_vs_stable(self):
        gate = {"new_full": "2/3", "old_full": "1/2"}
        rows = [dict(new_full=q, old_full=b) for q, b in
                [(1, 0), (Q(2, 3), Q(1, 2)), (Q(1, 2), 1), (1, 1), (1, 1), (1, Q(1, 2))]]
        self.assertEqual(crossings(rows, gate), dict(first=1, three=3, qualifying=[1, 3, 4, 5]))
        self.assertIsNone(crossings(rows[:3], gate)["three"])
        self.assertIsNone(crossings(rows[:1], gate)["first"])

    def test_early_stops(self):
        g = np.random.default_rng(871)
        x = g.integers(2, size=(81, 65)).astype(float)
        y = np.eye(5)[g.integers(5, size=len(x))]
        x[:, -1] = 1
        prior = start(65, 5)
        with TemporaryDirectory() as temp:
            compiler = Compiled(temp)
            for method in ("direct", "adam", "lbfgs"):
                saved = []
                train(x, y, prior, compiler, method, 4, lambda net: saved.append(digest(net)))
                self.assertEqual(len(saved), 5)
                for j, value in enumerate(saved):
                    fresh, _ = train(x, y, prior, compiler, method, j)
                    self.assertEqual(value, digest(fresh))
                with self.assertRaises(ValueError):
                    train(x, y, prior, compiler, method, -1)
