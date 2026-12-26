import unittest

import numpy as np

from .plane import calibration, direction, dynamic, routed, solve


class Plane(unittest.TestCase):
    def test_separator(self):
        c = np.eye(5)
        c[3] += c[0]+c[1]
        a = [0,1]
        u,info = solve(c,a)
        self.assertGreater(info["iterations"],0)
        self.assertLessEqual(info["other_max"],.65)
        self.assertLess(info["action_error"],1e-10)
        h = np.random.default_rng(0).normal(size=(56,5))
        expect = (h@c.T)[:,a].argmax(axis=1)
        np.testing.assert_array_equal((dynamic(h,c,u,a)@c.T).argmax(axis=1),expect)
        k = np.column_stack((np.ones(56),np.arange(56)))
        z = np.array([[1.],[0.]])
        v = direction(k,z)
        info = calibration(h,c,a,u,k@v)
        d = np.outer(v,u)*info["multiplier"]
        np.testing.assert_array_equal((routed(k,h,d,True)@c.T).argmax(axis=1),expect)
        np.testing.assert_array_equal(routed(k,h,d,False),h)
        with self.assertRaises(ValueError):
            routed(k,h,d,1)
        row = calibration(h,c,a,u,-k@v)
        self.assertEqual(row["nonpositive"],len(h))

    def test_duplicates(self):
        c = np.eye(5)
        c[4] = c[1]
        for ids in ([0,1],[1,1],[1,4],[-1,1]):
            with self.assertRaises(ValueError):
                solve(c,ids)
