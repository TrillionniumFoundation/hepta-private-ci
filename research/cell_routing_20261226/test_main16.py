import unittest

from main16 import perturb,rectangle


class Protection(unittest.TestCase):
    def test_rectangle(self):
        r = rectangle()
        self.assertLess(r["largest_difference"],1e-14)
        self.assertGreater(r["min_action_margin"],.9)
        self.assertGreater(r["outside_absolute"],1.)

    def test_nonlinear(self):
        rows = perturb()
        self.assertEqual(sum(r["anchors"] for r in rows),20480)
        self.assertTrue(all(0<r["median_ratio"]<=1 for r in rows))
        self.assertGreater(rows[2]["actual_over_point01"],3000)
