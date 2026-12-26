import unittest
import numpy as np

from construct import packed
from mass import Mass, RATIOS, select


class TestSourceWeights(unittest.TestCase):
    def test_weighted_counts(self):
        rng = np.random.default_rng(551)
        for n in (11,123,511):
            x = rng.integers(0,2,(n,16))
            y = rng.integers(0,2,(n,9))
            new = np.arange(n)%3==0
            for r in RATIOS.values():
                weights = np.where(new,r,1.)
                weights *= n/weights.sum()
                actual = Mass(new,r).product(packed(x),packed(y))
                np.testing.assert_allclose(actual, x.T@(weights[:,None]*y),atol=1e-10)

    def test_tie_break(self):
        ref = dict(old=.55,new=.60)
        m = {("double",8):ref, ("same",8):ref, ("quad",4):ref}
        self.assertEqual(select(m,ref),("quad",4))
        del m["quad",4]
        self.assertEqual(select(m,ref),("same",8))
        m["half",2] = dict(old=.75,new=.5)
        self.assertEqual(select(m,ref),("same",8))


if __name__=="__main__":
    unittest.main()
