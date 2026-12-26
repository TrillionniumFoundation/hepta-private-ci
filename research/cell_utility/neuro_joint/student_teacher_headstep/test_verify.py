import unittest

import numpy as np

from . import verify as v


class Witness(unittest.TestCase):
    def test_recheck(self):
        rng=np.random.default_rng(5831)
        for _ in range(100):
            scores=rng.integers(-10,11,(6,7))
            slope=rng.integers(-5,6,(6,7))
            mask=np.ones((6,7),bool)
            allowed=rng.integers(0,2,(6,7)).astype(bool)
            allowed[:,1]=True
            valid=[allowed[np.arange(6),(scores+t*slope).argmax(axis=1)].all() for t in range(9)]
            self.assertEqual(v.skip(scores,slope,mask,allowed,8)[0],next((i for i,x in enumerate(valid) if x),-1))
            self.assertEqual(v.final_bad(scores,slope,mask,allowed,8),next((i for i in range(9) if all(valid[i:])),-1))
