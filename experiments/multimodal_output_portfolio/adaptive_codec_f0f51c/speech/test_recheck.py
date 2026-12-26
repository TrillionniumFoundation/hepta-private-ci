import unittest

import numpy as np
from recheck import SCALE, canonical, signed, units


class TieTests(unittest.TestCase):
    def test_replicated_controls_and_order(self):
        r = np.random.default_rng(728).uniform(-0.04, 1, (960, 4))
        a = np.full((1, 960), 3)
        b = np.vstack((a, a + 1, a))
        self.assertEqual(canonical(r, a), canonical(r, b))
        c = canonical(r, a)
        self.assertEqual(signed(c, c), {"wins": 0, "ties": 8, "losses": 0, "p_sign": 1})
        b[1, 0] = 0
        self.assertEqual(signed(c, canonical(r, b))["ties"], 7)
        self.assertEqual(canonical(r, b), canonical(r, b[[1, 0, 2]]))

    def test_positive_and_negative_one_unit(self):
        root = [SCALE * 30] * 8
        other = root.copy()
        other[0] += 1
        other[3] -= 1
        self.assertEqual(
            signed(root, other), {"wins": 1, "losses": 1, "ties": 6, "p_sign": 0.75}
        )
        self.assertEqual(units(1.0), SCALE)
        with self.assertRaises(ValueError):
            units(0.0)


if __name__ == "__main__":
    unittest.main()
