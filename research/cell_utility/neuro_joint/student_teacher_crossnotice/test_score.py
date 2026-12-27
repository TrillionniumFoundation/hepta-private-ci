import unittest
import numpy as np

from .score import N, entries, options


class Pairing(unittest.TestCase):
    def test_conflict(self):
        # True decision on half 0 is on, true decision on half 1 is off.
        mask = np.full((N, 1), 4+1024, dtype=np.uint16)
        x, y = entries(mask, 0), entries(mask, 1)
        self.assertEqual(x[0, 2, 4, 6], -20*N)
        self.assertEqual(x[0, 3, 4, 4], 5*N)
        self.assertEqual(x[0, 0, 4, 2], 5*N)
        self.assertEqual(x[0, 1, 4, 7], 5*N)
        self.assertEqual(y[0, 0, 5, 6], -5*N)
        self.assertEqual(y[0, 2, 5, 0], 5*N)
        self.assertEqual(y[0, 3, 5, 1], 5*N)
        self.assertEqual(x[0, 2, 6, 6], -4*N)
        self.assertEqual(y[0, 0, 6, 6], -4*N)

    def test_agreement(self):
        mask = np.tile(np.array([0, 4+8+1024+2048], dtype=np.uint16), (N, 1))
        for h in (0, 1):
            x, diff = options(mask, h)
            self.assertEqual(int(diff.sum()), 0)
            for rule in x[4:7]:
                self.assertEqual(rule[0].tolist(), [0, 5])


if __name__ == "__main__":
    unittest.main()
