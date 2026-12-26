from unittest import TestCase

import numpy as np

from .codec import encode,decode,first,refine


class ResidualCodec(TestCase):
    def test_endpoints(self):
        y = np.zeros((1,5))
        x = np.array([[-1.,-.5,0.,.5,1.]])
        r = np.ones((1,1))
        for b in (3,8):
            raw,outside = encode(x,y,r,b)
            self.assertEqual(outside,0)
            center,half = decode(raw,y,r,b)
            q = 1./(1<<b)
            np.testing.assert_array_equal(center,x+np.array([[q,q,q,q,-q]]))
            self.assertEqual(half[0,0],q)
            with self.assertRaises(ValueError):
                decode(raw[:-1],y,r,b)
            with self.assertRaises(ValueError):
                decode(raw+b'a',y,r,b)
        with self.assertRaises(ValueError):
            decode(bytes([0,128]),y,r,3)

    def test_chain(self):
        random = np.random.default_rng(91)
        values = random.normal(size=(8,21,5))
        use = np.arange(21)%3==0
        centers,half,total = first(values,np.full(8,8.))
        self.assertEqual(total,21*35)
        original = centers.copy()
        for step in (3,3,8):
            r = half.copy()
            ask,size,_ = refine(values,centers,half,use,step)
            self.assertEqual(ask,49)
            self.assertEqual(size,49*(5 if step==8 else 2))
            np.testing.assert_array_equal(centers[:,~use],original[:,~use])
            np.testing.assert_array_equal(half[:,use],r[:,use]/(1<<step))
            self.assertTrue(np.all(np.abs(values-centers)<=half+1e-12))

    def test_invalid(self):
        x = np.ones((1,5))*2
        with self.assertRaises(ValueError):
            encode(x,np.zeros_like(x),np.ones((1,1)),8)

    def test_ties(self):
        from .....model import initialize
        from .scoring import simulate,VARIANTS
        p = initialize(71,2,True,dtype=np.float64)
        v = np.zeros((8,10,5))
        for widths in VARIANTS.values():
            q,report = simulate(p,v,np.ones(8),np.full(10,.5),widths)
            np.testing.assert_array_equal(q,np.full(10,.5))
            self.assertEqual(report["exact"],10)
            self.assertEqual(report["peak"],report["mean"])
            self.assertEqual(report["max_rounds"],report["rounds"])
            self.assertEqual(report["misses"],0)
