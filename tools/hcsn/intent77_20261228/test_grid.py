import unittest
import numpy as np
from .field import directly,features
from .grid import snap


class GridCheck(unittest.TestCase):
    def setUp(self):
        self.a,self.t=directly(features(['activate card','transfer pending','contactless','']))

    def test_small_errors(self):
        a,t=snap(self.a+2.e-6,self.t-1.e-5)
        np.testing.assert_allclose(a,self.a,atol=1.e-12)
        np.testing.assert_array_equal(t,self.t)

    def test_pair(self):
        self.a[0,0,1]+=.025
        with self.assertRaises(ValueError):
            snap(self.a,self.t)

    def test_bad(self):
        for value in [np.nan,-2.,.003]:
            a=self.a.copy()
            a[0,0,0]=value
            with self.assertRaises(ValueError):
                snap(a,self.t)
