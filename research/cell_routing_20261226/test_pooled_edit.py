import unittest
from itertools import product
import numpy as np

import contrast_edit as c
import pooled_edit as p


class Linear(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(498)
        self.x,self.u,self.names=(p.unit(rng.normal(size=(n,14))) for n in (71,55,8))
        self.y=rng.integers(0,7,size=len(self.u))
        self.hot=np.eye(len(self.names))[self.y]
        self.data=(self.u,self.y,self.names)
        self.truth=rng.integers(0,8,size=len(self.x))

    def test_within_and_first_order_conditions(self):
        s=p.collect(*self.data)
        centered=self.u-np.stack([self.u[self.y==k].mean(axis=0) for k in self.y])
        np.testing.assert_allclose(s.matrix("within"),centered.T@centered,atol=1e-14)
        for mode,r,b in product(p.MODE,p.REG,p.BETA):
            z=p.serve(s,self.names,(mode,r,b))
            row=z.weight@(s.matrix(mode)+r*np.eye(14))
            ref=self.hot.T@self.u+b*self.names
            np.testing.assert_allclose(p.unit(row),p.unit(ref),atol=2e-13)
            np.testing.assert_allclose(np.linalg.norm(z.weight,axis=1),1,atol=1e-14)

    def test_contrast_via_dual(self):
        x,y,q=self.data
        for temp in c.TEMP:
            order=np.exp(temp*(x@q.T))
            residual=self.hot-order/order.sum(axis=1,keepdims=True)
            for r,a in product(c.REG,c.WEIGHT):
                m=c.fit(*self.data,(temp,r,a))
                h=np.linalg.solve(x@x.T+r*np.eye(len(x)),residual)
                np.testing.assert_allclose(m.w,(1+r)*(h.T@x)+a*q,atol=5e-13)

    def test_join_and_exact_subset_removal(self):
        a,b,d=np.array_split(np.arange(len(self.u)),3)
        for create,solve in (
            (p.collect,lambda s:p.serve(s,self.names,("within",4.,1.)).weight),
            (lambda *x:c.moments(*x,16),lambda s:s.directions(2.))):
            def get(ids):
                return create(self.u[ids],self.y[ids],self.names)
            v,w,z=map(get,(a,b,d))
            merge=v.combine
            full=merge(w)
            merged=full.combine(z)
            expected=create(*self.data)
            np.testing.assert_allclose(solve(merged),solve(expected),atol=1e-13)
            remaining=merged.combine(w,-1)
            np.testing.assert_allclose(solve(remaining),solve(get(np.r_[a,d])),atol=1e-13)
            with self.assertRaises(ValueError):
                merge(create(self.u,self.y,-self.names))
            with self.assertRaises(ValueError):
                merge(expected,-1)

    def test_refits(self):
        for module in (p,c):
            rows=module.choose(*self.data,self.x,self.truth)
            self.assertEqual(len(set(tuple(a["params"]) for a in rows)),48)
            for row in rows:
                model=module.fit(*self.data,row["params"])
                self.assertEqual(row["hits"],int((model.act(self.x)==self.truth).sum()))
