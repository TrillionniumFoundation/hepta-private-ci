from unittest import TestCase

import numpy as np
from scipy.optimize import minimize

from .select import D,HEADS,PENALTY,SIZE,UNIFORM,head,mixtures,oof,weights
from .scoring import compare


class Selection(TestCase):
    def test_simplex(self):
        rng = np.random.default_rng(2412930)
        ids = np.repeat(np.arange(17),rng.integers(1,32,17))
        y = rng.integers(0,2,len(ids))
        w = weights(ids)
        np.testing.assert_allclose(np.bincount(ids,w),1/17)
        for _ in range(10):
            p = rng.random((len(y),D))
            state,audit = mixtures(p,y,ids)
            def cost(x):
                return w@((p@x-y)**2)+PENALTY*((x-UNIFORM)**2).sum()
            opt = minimize(cost,UNIFORM,method="SLSQP",bounds=[(0.,1.)]*D,
                           constraints={"type":"eq","fun":lambda v:v.sum()-1.},
                           options={"ftol":1e-12})
            self.assertTrue(opt.success)
            self.assertLessEqual(cost(state["alpha"]),opt.fun+1e-10)
            self.assertLess(audit["kkt"],1e-9)
        state,audit = mixtures(np.ones((len(y),D)),y,ids)
        np.testing.assert_allclose(state["alpha"],UNIFORM,atol=1e-10)
        self.assertEqual(audit["chosen"],HEADS[0])

    def test_leakage(self):
        rng = np.random.default_rng(2412931)
        ids = np.repeat(np.arange(11),3)
        n = len(ids)
        x = [rng.random((n,d)) for d in SIZE]
        x[-1] = x[-1].astype(np.float32)
        q = rng.random(n)
        y = rng.integers(0,2,n).astype(np.float32)
        labels = y.copy()
        labels[ids==3] = 1.-labels[ids==3]
        a,b = oof(x,q,y,ids),oof(x,q,labels,ids)
        self.assertTrue(np.array_equal(a[ids%5==3],b[ids%5==3]))
        self.assertFalse(np.array_equal(a[ids%5!=3],b[ids%5!=3]))
        for j in range(4):
            direct = np.linalg.solve(x[j].T@x[j]+4*np.eye(SIZE[j]),x[j].T@y)
            np.testing.assert_allclose(head(x[j],y,q,j),direct,rtol=0,atol=1e-11)

    def test_pairing(self):
        v = np.arange(17)/20.
        scores = dict(pair={"stack":v,"residual":v+.03},first={"stack":v-.01},second={"stack":v+.02})
        for k,result in compare(scores,1).items():
            expected = dict(first=.01,second=-.02,residual=-.03)[k]
            self.assertAlmostEqual(result["delta"],expected)
            np.testing.assert_allclose(result["interval"],expected)
