"""Independent counts of admissible answers after a prefix of verified labels."""
import unittest
import numpy as np

from ... import fit
from ..learn import initial, learn, coverage, decision


class Prefix(unittest.TestCase):
    def test_signatures(self):
        rng = np.random.default_rng(23615)
        for m in range(1, 10):
            for _ in range(24):
                x = rng.integers(0, 2, size=(m, 8)).astype(bool)
                signatures = np.column_stack((np.zeros(m, bool), x))
                groups = np.unique(signatures ^ signatures[0], axis=1).shape[1]
                live = initial()
                for row in x:
                    if decision(live, row) < 0:
                        live = learn(live, row, fit.hand(row), True)
                self.assertEqual(coverage(live), 2**(groups-1))
                self.assertLessEqual(groups, min(9, 2**(m-1)))
