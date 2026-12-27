import unittest
import numpy as np
from .score import mix,bootstrap


class Mixture(unittest.TestCase):
    def test_episode_reset(self):
        p = np.array([[.5,.3,.7],[.1,.2,.9],[.1,.4,.8],[.1,.4,.8]])
        w = np.array([.5,.25,.25])
        cost,guard,_ = mix(p,np.array([0,0,1]),np.array([2,1,1]),w)
        self.assertAlmostEqual(cost[:2].sum(),-np.log2(w@p[:3].prod(axis=0)))
        self.assertAlmostEqual(cost[-1],-np.log2(w@p[-1]))
        self.assertLessEqual(guard["largest_regret_bits"],2+1e-8)

    def test_family(self):
        r = np.ones(6)
        rates = dict(primary=r,pooled=.995*r,permuted=2*r)
        self.assertTrue(bootstrap(rates,"gpt",3)["pooled"]["passed"])
        self.assertFalse(bootstrap(rates,"o4",3)["pooled"]["passed"])
        self.assertTrue(bootstrap(rates,"o4",3)["permuted"]["passed"])
