import unittest

import numpy as np

from . import verify as v
from . import survey as s


class Survey(unittest.TestCase):
    def test_reread(self):
        x=np.array([[0,1],[0,1],[1,0]])
        keys=[((0,x.tolist()),[])]
        d=np.array([1,0])
        a,h,duplicated=v.rows(keys,d)
        self.assertEqual(duplicated,[0,0,1])
        self.assertEqual(h.tolist(),[1])
        self.assertEqual(a.tolist(),[[1,-1]])
        q=np.array([[0,1],[1,0]])
        records=s.census(q,d,a,h)
        v.review(records,q,a,h,d)
        records["packing"][0]*=2
        with self.assertRaises(Exception):
            v.review(records,q,a,h,d)
