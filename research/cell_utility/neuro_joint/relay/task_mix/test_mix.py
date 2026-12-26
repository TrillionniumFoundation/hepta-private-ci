from math import log
from unittest import TestCase

import numpy as np

from .mix import K,RATES,TOL,Router,counterexample,forecast
from .scoring import play,summarize


class Routing(TestCase):
    def test_binary(self):
        rng = np.random.default_rng(2412907)
        x = np.vstack((np.eye(K),np.zeros((1,K)),np.ones((1,K)),
                       np.full((1,K),.5),rng.random((500,K))))
        for kind in RATES:
            for w in (np.array([0.,1.,0.]),np.full(K,1./K),rng.dirichlet(np.ones(K))):
                p,gap = forecast(x,w,kind)
                self.assertLess(gap,TOL)
                np.testing.assert_allclose(p[K:K+3],[0.,1.,.5],rtol=0,atol=1e-14)
                if w[1]==1.:
                    np.testing.assert_allclose(p,x[:,1],rtol=0,atol=1e-14)
        c = counterexample()
        self.assertGreater(c["arithmetic_loss"],c["mix_loss"])

    def test_feedback(self):
        x = np.tile(np.array([0.,.5,1.]),(13,1))
        for kind in RATES:
            m = Router(kind)
            with self.assertRaises(ValueError):
                m.feedback(np.ones(13))
            initial = m.weights.copy()
            p = m.predict(x)
            with self.assertRaises(ValueError):
                m.predict(x)
            for y in (np.ones(12),np.zeros(14),np.full(13,.5)):
                with self.assertRaises(ValueError):
                    m.feedback(y)
            self.assertTrue(np.array_equal(m.weights,initial))
            np.testing.assert_allclose(p,.5)
            p[:] = 1.
            m.feedback(np.zeros(13))
            self.assertAlmostEqual(m.cumulative,.25)
            self.assertTrue(m.weights[0]>m.weights[1]>m.weights[2])
            with self.assertRaises(ValueError):
                m.feedback(np.zeros(13))

    def test_weighting(self):
        ids = np.repeat(np.arange(3),[1,28,5])
        x = np.tile(np.array([0.,.5,1.]),(len(ids),1))
        y = (ids==1).astype(float)
        y2 = y.copy()
        y2[-5:] = 1.
        a,b,_ = play(x,{},ids,y,"forward")
        z,_,_ = play(x,{},ids,y2,"forward")
        for k in RATES:
            np.testing.assert_array_equal(a[k][:-1],z[k][:-1])
            self.assertLess(max(b[k]["gaps"].values()),TOL)
        record = summarize([(a,b)])
        self.assertAlmostEqual(record["metrics"]["left"]["brier"],1./3.)
        self.assertAlmostEqual(record["metrics"]["right"]["brier"],.25)
        self.assertAlmostEqual(record["metrics"]["pooled"]["brier"],2./3.)
        self.assertAlmostEqual(record["bounds"]["substitution"]["bound"],log(K)/6.)

    def test_prefixes(self):
        rng = np.random.default_rng(2412908)
        for kind,rate in RATES.items():
            r = Router(kind)
            for i in range(128):
                n = (5*i)%17+1
                x = rng.random((n,K))
                y = rng.integers(0,2,n)
                r.predict(x)
                r.feedback(y)
                self.assertLessEqual(r.cumulative-r.total.min(),log(K)/rate+TOL)
                self.assertLessEqual(r.cumulative,r.mix_total+TOL)
