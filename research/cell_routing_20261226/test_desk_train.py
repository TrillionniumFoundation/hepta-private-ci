"""Exercise data-dependent inverses, scoring and the distinction between sources and samples."""
import unittest

import numpy as np

from desk_online import commit,counts
from desk_train import Inverse,adam,bp,descent,normal,solve


class Direct(unittest.TestCase):
    def setUp(self):
        self.x = np.random.default_rng(902).normal(size=(30,12))
        self.stream = [(1,((0,2),(1,3))),(3,((2,0),)),(2,((1,3),(1,3),(3,0)))]

    def test_retraction(self):
        r = Inverse(12)
        for _,events in self.stream:
            for j,a in events:
                r.step(self.x[j],a)
        for j,a in self.stream[0][1]:
            r.step(self.x[j],a,-1)
        n,y = counts(self.stream,2)
        self.assertEqual(n.sum(),4)
        self.assertEqual(n[2],1)
        self.assertEqual(n[1],2)
        np.testing.assert_allclose(r.w,solve(self.x,n,y),atol=1e-12)
        a,b = normal(self.x,n,y)
        np.testing.assert_allclose(a@r.P,np.eye(12),atol=1e-12)

    def test_online(self):
        s,t = (commit(self.x,self.stream,m) for m in ("inverse","rebuild"))
        for u,v in zip(s,t,strict=True):
            np.testing.assert_allclose(u,v,atol=1e-13)
        n,y = counts(self.stream,3)
        self.assertTrue(np.array_equal(adam(self.x,n,y).score(self.x),bp(self.x,n,y)))
        self.assertEqual(len(list(commit(self.x,self.stream,"one_pass"))),3)

    def test_quadratic(self):
        n,y = counts(self.stream,3)
        ref = solve(self.x,n,y)
        it,lo,hi,step = descent(self.x,n,y,ref)
        self.assertAlmostEqual(step,2/(lo+hi))
        w = np.zeros_like(ref)
        a,b = normal(self.x,n,y)
        for _ in range(it):
            self.assertGreater(np.max(abs(w-ref)),1e-8)
            w+=step*(b-a@w)
        self.assertLessEqual(np.max(abs(w-ref)),1e-8)

    def test_unobserved(self):
        r = Inverse(12)
        with self.assertRaises(ValueError):
            r.step(np.full(12,7.),2,-1)
        np.testing.assert_array_equal(r.w,0)
        self.assertTrue(np.array_equal(r.P,np.eye(12)/4))


if __name__=="__main__":
    unittest.main()
