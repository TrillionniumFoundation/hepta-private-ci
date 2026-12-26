from fractions import Fraction
from itertools import product
import unittest

import numpy as np

from corpus import Turn
from frontier import frontier
from student import K


class Frontier(unittest.TestCase):
    def test_exhaustive_three_occupied_entries(self):
        entry = np.array([0, 1, 2, 2, 0, 1])
        turns = [Turn(i, i, (), ()) for i in [0, 0, 0, 1, 1, 2]]
        weights = [Fraction(1, 9)]*3 + [Fraction(1, 6)]*2 + [Fraction(1, 3)]
        rng = np.random.default_rng(122)
        for _ in range(9):
            ok = rng.integers(0, 2, size=(6, K)).astype(bool)
            got = frontier(turns, entry, ok, ok[:, 0], list(range(K)))
            best = max(sum(w*int(ok[i, links[entry[i]]]) for i, w in enumerate(weights))
                       for links in product(range(K), repeat=3))
            self.assertEqual(Fraction(got["entry_ceiling"]["macro"]), best)

    def test_disjoint_coverage(self):
        turns = [Turn(i, i, (), ()) for i in range(2)]
        ok = np.zeros((2, K), dtype=bool)
        ok[0, 5] = True
        out = frontier(turns, np.zeros(2, int), ok, np.array([False, True]), list(range(K)))
        self.assertEqual(out["union"], dict(macro="1", hits=2))
        self.assertEqual(out["both"], dict(macro="0", hits=0))
