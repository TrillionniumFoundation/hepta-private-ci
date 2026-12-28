"""Directional mass-preserving differences for the exponential moment objective."""
import unittest
from direct import np,project,minimize,objective


class DirectTests(unittest.TestCase):
    def test_tangent(self):
        r=np.random.default_rng(534)
        f=r.normal(size=(12,9,4,7))
        gram=f@f.transpose(0,1,3,2)/7
        w=r.dirichlet(np.ones(4),12)
        mu=r.dirichlet(np.ones(9*21)).reshape(21,9)
        _,g=objective(w,gram,mu)
        for _ in range(12):
            dx=r.normal(size=(12,4))
            dx-=dx.mean(1)[:,None]
            fd=(objective(w+1.e-6*dx,gram,mu)[0]-objective(w-1.e-6*dx,gram,mu)[0])/2.e-6
            self.assertLess(abs(fd-(g*dx).sum()),1.e-8)
        a,d=minimize(w,gram,mu)
        self.assertLess(d["end"],d["start"])
        self.assertLess(d["stationarity"],1.e-6)
        self.assertGreaterEqual(a.min(),0)
        np.testing.assert_allclose(project(a),a,atol=1.e-10)

    def test_duplicate_experts(self):
        w=np.array([[.3,.7]]*12)
        gram=np.ones((12,2,2,2))
        prior=np.ones((21,2))/42
        x,d=minimize(w,gram,prior)
        np.testing.assert_allclose(x,w)
        self.assertAlmostEqual(d["end"],d["start"])
        self.assertAlmostEqual(d["stationarity"],0)
