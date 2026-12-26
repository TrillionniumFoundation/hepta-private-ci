from unittest import TestCase

import numpy as np

from . import verify as v


class Check(TestCase):
    def test_classes(self):
        examples=[([(0,1),(1,3),(8,1)],1),([(0,2),(1,6)],0)]
        row,d,r=v.dimensions(examples)
        self.assertEqual((d,r),(3,2))
        self.assertTrue(np.array_equal(row,v.s.w.pack_stats(examples)))

    def test_bound(self):
        raw=np.zeros(v.s.w.SIZE,dtype="<i2").tobytes()
        q=np.zeros(v.s.w.N,dtype=np.int32)
        v.receipt(raw,q,q)
        with self.assertRaises(ArithmeticError):
            v.receipt(raw,q+1,q)
