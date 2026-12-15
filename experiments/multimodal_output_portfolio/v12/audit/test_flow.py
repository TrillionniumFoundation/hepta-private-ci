import unittest
import numpy as np
from flow import feedback, panel


class FlowTests(unittest.TestCase):
    def test_paid_prefix(self):
        initial = np.zeros((2,3))
        calls = [0]*3
        def step(m):
            calls[m] += 1
            return initial+calls[m]*(m+1)
        count, values = feedback(30,initial,step)
        self.assertEqual(count,calls)
        self.assertEqual(sum(count),30)
        for m in range(3):
            np.testing.assert_array_equal(values[m],initial+count[m]*(m+1))
        with self.assertRaises(ValueError):
            feedback(76,initial,step)

    def test_equal_velocities(self):
        t = np.broadcast_to(np.arange(26)[None,:,None,None],(3,26,2,4)).astype(float)
        for total in [3,30,60,75]:
            r = panel(t,total)
            self.assertEqual(r["balanced"],r["observed"])
            self.assertAlmostEqual(r["observed_risk"],r["oracle_risk"])
            self.assertEqual(r["batch_nfe"],2*total)
