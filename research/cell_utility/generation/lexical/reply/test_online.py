"""Enumerate two independent causal predictors under all binary sequences."""
from itertools import product
import unittest
import numpy as np

from .online import compare,fixed,sequential,verify


class Posterior(unittest.TestCase):
    def test_enumerate(self):
        for n in (1,2,3,4):
            total,static = 0.,0.
            for path in product((0,1),repeat=n):
                a,b = [],[]
                for j,x in enumerate(path):
                    p = .2 if sum(path[:j])%2 else .65
                    a.append(p if x else 1-p)
                    b.append(.8 if x else .2)
                x,y = np.log(a),np.log(b)
                mix,w = sequential(x,y,np.array([n]))
                p = np.exp(mix.sum())
                self.assertAlmostEqual(p,.5*(np.prod(a)+np.prod(b)))
                for j,value in enumerate(w):
                    self.assertAlmostEqual(value,np.prod(b[:j])/(np.prod(a[:j])+np.prod(b[:j])))
                total += p
                static += np.exp(fixed(x,y).sum())
            self.assertAlmostEqual(total,1.)
            self.assertAlmostEqual(static,1.)

    def test_reset_and_future(self):
        a = np.log([.8,.9,.5,.1,.6,.25])
        b = np.log([.2,.3,.15,.7,.7,.75])
        n = np.array([3,2,1])
        p,w = sequential(a,b,n)
        self.assertTrue(np.array_equal(w[[0,3,5]],np.full(3,.5)))
        other = b.copy()
        other[1:3] = -300.
        q,z = sequential(a,other,n)
        self.assertEqual(p[0],q[0])
        self.assertEqual(w[1],z[1])
        np.testing.assert_array_equal(w[3:],z[3:])
        np.testing.assert_array_equal(p[3:],q[3:])

    def test_complementarity_and_cost(self):
        a = np.log([.99,.99,.01,.01])
        b = np.log([.01,.01,.99,.99])
        n = np.array([2,2])
        p,_ = sequential(a,b,n)
        trial = verify(a,b,p,n,np.array([0,1]),n)
        for k in ("left","right"):
            self.assertGreater(trial[k+"_gain_possible"],trial["overhead"])
        self.assertGreater(p.sum(),fixed(a,b).sum())
        self.assertLess(trial["overhead"],.5)
        p,_ = sequential(a,a,n)
        self.assertAlmostEqual(verify(a,a,p,n,np.array([0,1]),n)["overhead"],0.)
        with self.assertRaises(ValueError):
            verify(a,b,p,n,np.array([0,1]),n)

    def test_can_lose_to_static(self):
        a,b = np.log([.9,.1]),np.log([.1,.9])
        n = np.array([2])
        p,_ = sequential(a,b,n)
        self.assertGreater(fixed(a,b).sum(),p.sum())
        self.assertAlmostEqual(a.sum(),p.sum())
        self.assertAlmostEqual(b.sum(),p.sum())

    def test_family(self):
        rates = {p:{k:np.full(17,1. if k=="online" else 2.)
                    for k in ("left","right","online","fixed")} for p in ("A","B")}
        for row in compare(rates,0).values():
            self.assertEqual(len(row),3)
            for item in row.values():
                self.assertTrue(item["passed"])
                self.assertEqual(item["interval"],[1.,1.])


if __name__=="__main__":
    unittest.main()
