import unittest
import numpy as np

from .intervals import factors, gated


class FrequencyTests(unittest.TestCase):
    def test_two_directions(self):
        rng = np.random.default_rng(402)
        w = rng.standard_normal((2,63)).astype('f4')
        h = rng.standard_normal((21,63)).astype('f4')
        a = rng.random((len(h),2))/2
        b = rng.random(len(h))
        c = factors(a,b)
        v = np.stack([(w[0]+w[1])/2,w[0]/2])
        np.testing.assert_allclose(((h@w.T)*c[:,:2]).sum(1)+c[:,2],
                    (h*(a@v)).sum(1)+b,atol=2.e-6)
        with self.assertRaises(ValueError):
            factors(a,np.full(len(a),np.nan))

    def test_prior_segment_only(self):
        y = np.array([1,1,0,0,0,0,1])
        p = np.ones_like(y)
        q = np.zeros_like(y)
        out = gated(y,p,q,2)
        np.testing.assert_array_equal(out,[0,0,1,1,0,0,0])
        y[3:] = 1
        np.testing.assert_array_equal(gated(y,p,q,2)[:4],out[:4])

    def test_tie_returns_to_parent(self):
        np.testing.assert_array_equal(gated(np.array([1,0,1]),np.ones(3),np.zeros(3),2),[0,0,1])
        with self.assertRaises(ValueError):
            gated(np.zeros(1),np.zeros(2),np.zeros(2),2)
