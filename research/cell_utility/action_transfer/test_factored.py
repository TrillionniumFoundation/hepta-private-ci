import numpy as np
import unittest
from .factored import fit
from .model import direct


class Equivalence(unittest.TestCase):
    def test_batch(self):
        rng = np.random.default_rng(356)
        x = rng.choice([0,1,-1],p=[.9,.05,.05],size=(175,28)).astype(np.float32)
        x[:,-1] = 1
        y = np.arange(len(x))%6
        group = np.arange(len(x))%8
        args = x,y,group,list(range(8)),41
        (a,b),up = direct(*args,"joint")
        for method in ("sparse","block","central"):
            (u,v),cost = fit(*args,method)
            self.assertLess(cost["up"],up)
            np.testing.assert_allclose(u,a,atol=1e-9)
            np.testing.assert_allclose(v,b,atol=1e-9)
