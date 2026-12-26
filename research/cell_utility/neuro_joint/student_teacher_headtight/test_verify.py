import unittest

import numpy as np

from . import verify as v


class Check(unittest.TestCase):
    def test_retain(self):
        x=np.arange(85)
        self.assertEqual(v.receipt(x,[[5,20]],1)[5],20)
        with self.assertRaises(Exception):
            v.receipt(x,[[1,1]],1)
        with self.assertRaises(Exception):
            v.receipt(x,[[10,1],[10,2]],2)

    def test_aggregate(self):
        x=np.arange(85)
        matrix=np.vstack([x*0,x*0])
        matrix[:,:2]=[[1,-1],[-1,2]]
        rows=[set()]
        v.add(rows,matrix,np.array([0,2]),x[None],[[0,1],[1,1]])
        self.assertEqual(rows,[{4}])
