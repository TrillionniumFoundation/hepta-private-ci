import unittest

import numpy as np

from . import native as n


class Exact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proc=n.build()

    def test_random(self):
        rng=np.random.default_rng(777013)
        for _ in range(500):
            groups=rng.integers(1,1024,size=rng.integers(0,21)).tolist()
            values=[j.bit_count() for j in range(1024) if not (j&(j>>1)&341) and all(k&j for k in groups)]
            if values:
                self.assertEqual(n.choose(self.proc,groups,min(values))[0],1)
            if not values or min(values)>0:
                self.assertEqual(n.choose(self.proc,groups,min(values,default=7)-1)[0],0)

    def test_bound(self):
        self.assertEqual(n.choose(self.proc,[1,4],2,1)[0],-1)
        self.assertEqual(n.choose(self.proc,[1<<169],1)[:2],(1,1<<169))
        self.assertEqual(n.choose(self.proc,[1<<169,1<<168],2)[0],0)
        self.assertEqual(n.fields((1<<169)|4),[1,169])
