from unittest import TestCase

import numpy as np

from . import run as r


class Observe(TestCase):
    def test_old(self):
        data=np.zeros((2+432*r.c.BLOCKS,r.s.w.SIZE),dtype="<i2")
        route=np.zeros(len(data),dtype=np.uint8)
        route[1]=1
        data[:2,0]=2
        for j in range(r.c.BLOCKS):
            i=2+432*j
            data[i,0]=1
            data[i+1,0]=-1
            data[i+430,0]=1
            data[i+431,0]=-1
        groups=r.observe(2,data,route)
        self.assertEqual(int(groups["new"].sum()),1)
        self.assertEqual(int(groups["old"].sum()),1)
        self.assertEqual(int(groups["active"].sum()),4*r.c.BLOCKS)
        data[2,0]=3
        with self.assertRaises(ArithmeticError):
            r.observe(2,data,route)
