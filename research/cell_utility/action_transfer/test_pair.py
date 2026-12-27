import unittest
import numpy as np
from .pair import calibrate,groups


class Pair(unittest.TestCase):
    def test_groups(self):
        self.assertEqual(groups([1,0,4,5]),[0,2])
        for s in ([],[0],[0,2],[True,0],[-1,-2],[6,7,8,9]):
            self.assertRaises(ValueError,groups,s)

    def test_cap(self):
        a = np.array([-np.inf,-3.,-1.,0.,2.])
        b = np.array([-np.inf,-4.,-1.,.5])
        x = np.array([[4,6,3,3],[3,5,2,3],[3,7,1,2],[3,7,0,2],[1,0,0,1]])
        y = np.array([[1,4,1,4],[1,3,1,4],[1,4,1,4],[0,0,0,1]])
        t,z,n,m,_ = calibrate([(a,x),(b,y)],20)
        self.assertEqual((t,z,n,m),(0.,[4,11,1,6],7,4))
        self.assertRaises(ValueError,calibrate,[(a[::-1],x)],20)
