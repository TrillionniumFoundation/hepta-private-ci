from itertools import product
import unittest
import numpy as np
from support_gate import gated


class Support(unittest.TestCase):
    def test_outside(self):
        for flags in product((False,True),repeat=4):
            s = np.array(flags)
            for p,q,y in product(range(4),repeat=3):
                z = gated(np.array([p]),np.array([q]),s)[0]
                if not s[y]:
                    self.assertEqual(z==y,p==y)
                if z!=p:
                    self.assertTrue(s[p] and s[z] and z==q)

    def test_inside_can_lose(self):
        s = np.array([True,True,False])
        p,q = np.array([1]),np.array([0])
        self.assertEqual(gated(p,q,s)[0],0)
        self.assertNotEqual(gated(p,q,s)[0],1)
