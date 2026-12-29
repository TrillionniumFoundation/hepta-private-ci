from itertools import product
import unittest
import numpy as np
from .interval import certified
from .device import proposals


class IntervalTest(unittest.TestCase):
    def test_corners(self):
        gen=np.random.default_rng(4880129)
        n=600
        s,v=gen.integers(-5,6,(2,n,4)).astype(float)
        legal=gen.integers(0,2,(n,4)).astype(bool)
        choice=certified(s,v,legal,1.)
        self.assertGreater((choice>=0).sum(),100)
        for signs in product((-1,1),repeat=8):
            trial=proposals(dict(ACT=s+signs[:4],VERIFY=v+signs[4:]),legal)
            np.testing.assert_array_equal(choice[choice>=0],trial[choice>=0])

    def test_approval(self):
        self.assertEqual(certified([5,6,0,0],[1,1,0,0],[1,1,0,0],.6),-1)
        self.assertEqual(certified([5,6,0,0],[1,1,0,0],[1,0,0,0],.6),1)
        self.assertEqual(certified([5,-1,0,0],[-1,1,0,0],[1,1,0,0],.6),0)

    def test_bad_data(self):
        for x in (0.,-1.,np.inf,np.nan):
            with self.assertRaises(ValueError):
                certified([x]*4,[1]*4,[1,0,0,2] if x==0 else [0]*4,x)
