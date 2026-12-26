import unittest

import numpy as np

from . import score as z


class Integration(unittest.TestCase):
    def test_tv(self):
        a=np.array([3,-1]*108)
        b=np.array([-3,1]*108)
        self.assertEqual(z.interval(a,b),[216,-216,-216,216,-432,432,"1/2"])
        self.assertIsNone(z.interval(a,a)[-1])

    def test_unequal(self):
        a=np.array([8,2,0,4,2])
        route=np.array([0,1,0,0,1])
        weights=np.array([12,60])
        v=z.one(a,route,weights)
        self.assertEqual(v.tolist(),[[10,2,6,6],[216,120,168,168]])

    def test_peak(self):
        counts=np.array([[4,3],[2,0]])
        data=np.array([[[0,1],[1,0]],[[0,0],[1,1]]])
        self.assertEqual(z.hits(counts,data).tolist(),[[4,5],[6,3]])
