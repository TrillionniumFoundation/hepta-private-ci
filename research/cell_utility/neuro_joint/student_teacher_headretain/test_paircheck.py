import unittest

import numpy as np

from . import paircheck as p


class Test(unittest.TestCase):
    def test_cardinality(self):
        rng=np.random.default_rng(177)
        for _ in range(60):
            mask=rng.integers(1,1024,size=14).tolist()
            value=min(k.bit_count() for k in range(1024) if all(k&x for x in mask))
            self.assertFalse(p.smaller(mask,value-1)[0])
            self.assertTrue(p.smaller(mask,value)[0])
