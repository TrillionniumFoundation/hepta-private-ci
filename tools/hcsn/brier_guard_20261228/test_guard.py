import math
import unittest
import numpy as np

from .guard import endpoints,install,evaluate


class EnvelopeTests(unittest.TestCase):
    def test_singleton(self):
        for p in [0.,1.,1.e-20,.27,.50001,.99]:
            _,a,b = endpoints(np.array([p]),np.array([400.]))
            np.testing.assert_allclose([a,b],p,atol=2.e-15)

    def test_worst_sides(self):
        r = np.random.default_rng(186)
        for k in (2,5,24):
            for step in range(160):
                p = r.random(k)
                if step<10:
                    p = np.rint(p)
                g,lo,hi = endpoints(p,r.random(k)*step)
                self.assertLessEqual(lo,hi)
                self.assertLessEqual(hi**2,g[0]+1.e-13)
                self.assertLessEqual((1-lo)**2,g[1]+1.e-13)
                self.assertTrue(lo-1.e-13<=.5*(1+g[0]-g[1])<=hi+1.e-13)

    def test_correction(self):
        x = np.array([.7,.1,1.])
        w = np.array([.1,.5,.45])
        y,sq = install(x,w,.8)
        self.assertAlmostEqual(float(y@x),.8,places=6)
        self.assertAlmostEqual(np.linalg.norm(y-w)**2,sq,places=6)
        for v in [[-1,7,0],[0,10,-1]]:
            self.assertGreater(np.linalg.norm(y-w+v)**2,sq)

    def test_adversarial_and_lookahead(self):
        rng = np.random.default_rng(231)
        pred = np.column_stack((np.zeros(60),np.ones(60),rng.random(60)))
        x = rng.normal(size=(60,3)).astype('f4')
        x[:,2] = 1
        theta = rng.normal(size=(60,3)).astype('f4')
        y = np.zeros(60,int)
        for step in range(60):
            _,t,_ = evaluate(pred[:step+1],x[:step+1],theta[:step+1],y[:step+1])
            y[step] = int(t[-1,0]<.5)
        w,events,res = evaluate(pred,x,theta,y)
        self.assertLess(res['max_prefix_gap'],.5*math.log(3)+res['rounding']+1.e-10)
        y[30:] = 1-y[30:]
        v,t,_ = evaluate(pred,x,theta,y)
        np.testing.assert_array_equal(v[:31],w[:31])
        np.testing.assert_array_equal(t[:31],events[:31])

    def test_refuse(self):
        for a,b in [([np.nan],[0]),([1.1],[0]),([0],[-1]),([],[])]:
            with self.assertRaises(ValueError):
                endpoints(np.array(a),np.array(b))
        with self.assertRaises(ValueError):
            install(np.zeros(3),np.ones(3),.5)
