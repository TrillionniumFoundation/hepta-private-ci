import unittest
import numpy as np
from .wide_score import paired


class Bounds(unittest.TestCase):
    def test_symmetric(self):
        b=np.tile([0,1,2,0,1,0,0],(100,1))
        d=b.copy()
        d[:,0]=1
        d[:,3]=1
        p=paired(d,dict(same=d,weak=b))
        self.assertEqual(p["same"]["lower"],[0.,0.])
        self.assertEqual(p["weak"]["lower"],[1.,1.])
        self.assertFalse(paired(b,dict(strong=d))["strong"]["noninferior"])
        b[0,2]=1
        with self.assertRaises(ValueError):
            paired(d,dict(bad=b))
