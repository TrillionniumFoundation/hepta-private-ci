"""Synthetic constraints only. No archived model is consumed by these tests."""
import unittest
import numpy as np
if __package__:
    from .run import fit, LIMIT
    from . import certificate as cert
else:
    from run import fit, LIMIT
    import certificate as cert


class StaticLPTests(unittest.TestCase):
    def test_separable_hidden_state(self):
        x = np.r_[1., np.zeros(47), 1.]
        y = np.r_[-1., np.zeros(47), 1.]
        v, stats = fit([(x,1,.04), (y,2,.01), (x,0,0.)])
        self.assertGreater(float(x @ v), .04)
        self.assertTrue(0. < float(y @ v) < .01)
        self.assertLessEqual(float(x @ v), LIMIT)
        self.assertLessEqual(stats["norm_all_rows"], 5/8)
        self.assertAlmostEqual(stats["objective"], 1.)

    def test_same_hidden_cannot_be_separated(self):
        h = np.r_[np.zeros(48), 1.]
        v, stats = fit([(h,1,.04), (h,2,.01)])
        self.assertTrue(0. < float(h @ v) < .01)
        self.assertLess(stats["objective"], .25)

    def test_zero_margin_fails_closed(self):
        h = np.r_[np.zeros(48), 1.]
        v, stats = fit([(h,1,.04), (h,2,0.)])
        np.testing.assert_array_equal(v, np.zeros(49))
        self.assertEqual(stats["status"], "zero_margin_noop")


class IntegerWitnessTests(unittest.TestCase):
    def setUp(self):
        unit = 1 << 40
        # Two identical hidden rows require incompatible score reductions.
        self.data = ([[0,unit], [0,unit]], [unit//2,unit//4], [0], [1], unit)

    def test_strict_pair(self):
        self.assertTrue(cert.test_pair(self.data,0,1))
        self.data[0][1][0] = 1 << 40
        self.assertFalse(cert.test_pair(self.data,0,1))

    def test_weak_duality(self):
        # Add twice the unsafe upper bound and twice the single safe
        # witness row, canceling d. This yields z <= 1/2 + 4*tol.
        good = [[0,2*cert.D], [3,2*cert.D]]
        self.assertEqual(cert.verify(self.data, good, [1])["joint_upper"], 0)
        self.assertEqual(cert.verify(self.data, [], [1])["joint_upper"], 1)
        with self.assertRaises(AssertionError):
            cert.verify(self.data, [[0,-1]], [1])


if __name__ == "__main__":
    unittest.main()
