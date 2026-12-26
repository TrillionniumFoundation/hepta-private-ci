import unittest

import numpy as np

from . import retry as v


class Retry(unittest.TestCase):
    def test_original_coordinates(self):
        a=np.array([[2,0],[-1,0]])
        h=np.array([1,-1])
        q=np.array([3,9])
        w,_=v.retry(a,h,q,[0])
        self.assertEqual(w.tolist(),[1,9])

    def test_no_integer(self):
        a=np.array([[2,0],[-2,0]])
        h=np.array([1,-1])
        q=np.array([0,1])
        w,_=v.retry(a,h,q,[0])
        self.assertIsNone(w)
