import unittest
import numpy as np
if __package__:
    from . import flux
else:
    import flux


class EventTests(unittest.TestCase):
    def setUp(self):
        # One active state and two refractory states with identical recovery rate.
        self.q=np.array([[-3.,1.,2.],[.75,-.75,0.],[.75,0.,-.75]])

    def test_independent_scalar_solution(self):
        for t in (0.,.01,.5,1.5):
            p,c,f,density,_=flux.check(self.q,t)
            ratio=np.array([1.,2.])/3
            r=3.75
            occupancy=3/r*(1-np.exp(-r*t))
            resets=.75*(3/r)*(t-(1-np.exp(-r*t))/r)
            np.testing.assert_allclose(f[0],(1-np.exp(-3*t))*ratio,atol=1e-13)
            np.testing.assert_allclose(density[0],3*np.exp(-3*t)*ratio,atol=1e-13)
            np.testing.assert_allclose(p[0,-2:],occupancy*ratio,atol=1e-13)
            np.testing.assert_allclose(c[0,2:],resets*ratio,atol=1e-13)
            np.testing.assert_allclose(c[0,:2],(resets+occupancy)*ratio,atol=1e-13)

    def test_return_law_does_not_change_first_hit(self):
        q2=self.q.copy()
        q2[1:]*=2
        a=flux.check(self.q,1.)
        b=flux.check(q2,1.)
        np.testing.assert_allclose(a[2],b[2],atol=1e-13)
        self.assertGreater(np.max(abs(a[0]-b[0])),.05)

    def test_no_recovery(self):
        self.q[1:]=0.
        p,c,f,_,_=flux.check(self.q,1.)
        np.testing.assert_allclose(p[0,-2:],f[0],atol=1e-12)
        np.testing.assert_allclose(c[0,:2],f[0],atol=1e-12)
        np.testing.assert_array_equal(c[:,2:],0.)

    def test_bad_rates_and_labels(self):
        with self.assertRaises(ValueError):
            flux.check(self.q,-1.)
        self.q[2,:]=[0,.75,-.75]
        with self.assertRaises(ValueError):
            flux.check(self.q,1.)


if __name__=="__main__":
    unittest.main()
