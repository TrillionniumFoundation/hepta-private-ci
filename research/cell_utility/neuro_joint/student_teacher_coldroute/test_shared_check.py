from unittest import TestCase
from itertools import product
import numpy as np
from .shared_check import cartesian,reduce_orders
from .shared import shared
from .family_limits import N


class Explicit(TestCase):
    def test_masks(self):
        rng=np.random.default_rng(519)
        gain=rng.integers(-2,4,size=(4,N,12,3))
        failures=(gain<0)|(rng.integers(0,4,size=gain.shape)==0)
        keys=rng.integers(0,10,size=(4,N,3),dtype="u2")
        a=shared(gain,failures,keys)
        b=reduce_orders(gain.reshape(4,N*12,3),failures.reshape(4,N*12,3),keys)
        for x,y in zip(a,b):
            self.assertTrue(np.array_equal(x,y))

    def test_all_pairs(self):
        rng=np.random.default_rng(59)
        for count in (1,2):
            for _ in range(32):
                families=[]
                expected=[(0,0)]
                for i in range(3):
                    pair=[(rng.integers(-60,97,size=9),rng.integers(0,6,size=9)) for j in range(count)]
                    families.append(pair)
                    for item in product(*[list(zip(*p)) for p in pair]):
                        expected.append(tuple(map(sum,zip(*item))))
                (total,wins,net,joint),n=cartesian(families,limit=6)
                self.assertEqual(total,max(s for s,x in expected))
                self.assertEqual((wins,net),max((x,s) for s,x in expected))
                self.assertEqual(joint,max((s for s,x in expected if x>=6),default=None))
                self.assertEqual(n,len(expected)-1)
