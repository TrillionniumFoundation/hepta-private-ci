import unittest
import numpy as np
from rank_edit import fit, frob, objective, stats


class Edit(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(528286)
        self.p = rng.normal(size=(11,7))
        self.x = rng.normal(size=(32,11))*np.arange(11)
        self.y = rng.integers(0,5,size=32)

    def test_rank_and_metric(self):
        for mode in ["free","columns","anchors"]:
            b = fit(stats(self.x,self.y,7),self.p,mode)
            opt = objective(self.x,self.y,self.p,b.update(len(b.singular)))
            for r in range(len(b.singular)+1):
                update = b.update(r)
                value = objective(self.x,self.y,self.p,update)
                self.assertLessEqual(np.linalg.matrix_rank(update,tol=1e-9),r)
                self.assertAlmostEqual(value-opt,np.sum(b.singular[r:]**2),places=8)
                self.assertGreaterEqual(objective(self.x,self.y,self.p,b.update(r,True))+1e-9,value)
                if mode=="anchors":
                    self.assertLess(frob(self.p[:,5:].T@update),1e-9)
                    self.assertFalse(update[:,5:].any())

    def test_ordinary_loses(self):
        b=fit(stats(self.x,self.y,7),self.p,"free")
        self.assertGreater(objective(self.x,self.y,self.p,b.update(2,True)),
                           objective(self.x,self.y,self.p,b.update(2))+0.01)

    def test_closed_form(self):
        state=stats(self.x,self.y,7)
        b=fit(state,self.p,"free")
        want=np.linalg.solve(state.gram+64*np.eye(11),state.rhs+64*self.p)
        np.testing.assert_allclose(self.p+b.update(7),want,atol=1e-11)

    def test_all_zeros(self):
        b=fit(stats(self.x*0,self.y,7),self.p,"anchors")
        self.assertEqual(frob(b.update(len(b.singular))),0.)

    def test_zero_dimension(self):
        b=fit(stats(self.x[:0],self.y[:0],7),self.p,"anchors")
        self.assertEqual(b.update(0).shape,self.p.shape)
        self.assertEqual(frob(b.update(0)),0.)

    def test_one_target_with_duplicate_anchors(self):
        y = np.ones(len(self.y),dtype=int)
        p = np.repeat(self.p[:,:1],7,axis=1)
        b=fit(stats(self.x,y,7),p,"anchors")
        self.assertEqual(b.u.shape,(11,10))
        self.assertLess(frob(p.T@b.update(1)),1e-9)

    def test_rebase(self):
        first = stats(self.x[:8],np.zeros(8,dtype=int),7)
        second = stats(self.x[8:],self.y[8:]+1,7)
        full = first.combine(second)
        reduced = full.combine(first,-1)
        self.assertEqual(reduced.counts[0],0)
        b,c = [fit(t,self.p,"anchors") for t in (reduced,second)]
        np.testing.assert_allclose(b.update(2),c.update(2),atol=1e-10)
        with self.assertRaises(ValueError):
            second.combine(first,-1)

    def test_bad_rank(self):
        b=fit(stats(self.x,self.y,7),self.p,"free")
        for r in (-1,True,8):
            with self.assertRaises(ValueError):
                b.update(r)
