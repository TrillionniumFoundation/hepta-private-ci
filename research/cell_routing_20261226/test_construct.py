import unittest

import numpy as np

from compact import RIDGE
from construct import dictionary, extend, fit_output, pair_matrix


def optimum(x,y,pairs):
    w,u,v = fit_output(x,y,pair_matrix(pairs,x.shape[1]))
    r = x@w+np.maximum(x@u,0)@v-y
    return ((r*r).sum()+RIDGE*((w*w).sum()+(v*v).sum()))/2


class TestConstruction(unittest.TestCase):
    def test_all_schur_gains(self):
        for seed in range(4):
            rng = np.random.default_rng(seed)
            x = rng.integers(0,2,(80,9)).astype(float)
            x[:,-1] = 1
            y = np.eye(4)[rng.integers(0,4,len(x))]
            def verify(labels,previous,gain,selected):
                a = optimum(x,y,previous)
                for j,pair in enumerate(labels):
                    if pair not in previous:
                        self.assertAlmostEqual(gain[j],a-optimum(x,y,[*previous,pair]),places=9)
                self.assertTrue(gain[selected] > 0)
            for k,(w,u,v) in extend(x,y,8,verify):
                self.assertEqual(u.shape,(9,k))
                a,b,c = fit_output(x,y,u)
                np.testing.assert_allclose(w,a,atol=1e-11)
                np.testing.assert_allclose(v,c,atol=1e-11)

    def test_repeated_columns(self):
        x = np.asarray([[0,0,0,1],[0,1,1,1],[1,0,0,1],[1,1,1,1]])
        _,labels,_ = dictionary(x)
        self.assertEqual(labels,[(0,1)])
        y = (x[:,0]*x[:,1])[:,None]
        np.testing.assert_array_equal(np.maximum(x@pair_matrix(labels,4),0), y)
        with self.assertRaises(ValueError):
            list(extend(x,y,2))
        with self.assertRaises(ValueError):
            list(extend(x+.5,y,1))


if __name__ == "__main__":
    unittest.main()
