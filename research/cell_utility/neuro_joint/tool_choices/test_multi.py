"""Multi-output gains versus individual refits and gradient versus directional differences."""
import unittest
import numpy as np
from threadpoolctl import threadpool_limits
from . import multi as m


class GateTest(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(975)
        self.x=m.opt.Inputs(*(rng.integers(0,9,size=(111,7))/8 for _ in range(4)))
        self.theta=rng.normal(0,.4,(7,5))
        self.y=np.eye(6)[rng.integers(0,6,size=111)]
        self.rng=rng

    def test_schur(self):
        z=m.hidden(self.x,self.theta)
        gram=z.T@z+4*np.eye(8)
        rhs=z.T@self.y
        for coord in (0,3,6):
            options=self.theta[coord]+m.menu(True)
            candidate=[]
            direct=[]
            for v in options:
                t=self.theta.copy()
                t[coord]=v
                current=m.hidden(self.x,t)
                candidate.append(current[:,coord])
                direct.append(m.objective(current,self.y,m.ridge(current,self.y),t))
            q=np.column_stack(candidate)
            reward=m.gains(gram,rhs,coord,z.T@q,4+np.sum(q*q,axis=0),q.T@self.y,options)
            np.testing.assert_allclose(reward-reward[0],np.subtract(direct[0],direct),atol=1e-10,rtol=0)

    def test_derivative(self):
        _,g,_=m.conditional(self.x,self.y,self.theta)
        for _ in range(10):
            h=self.rng.normal(size=g.shape)
            def loss(direction):
                t=self.theta+1.e-5*direction
                z=m.hidden(self.x,t)
                return m.objective(z,self.y,m.ridge(z,self.y),t)
            self.assertAlmostEqual((loss(h)-loss(-h))/2.e-5,np.sum(h*g),places=6)

    def test_fixed_targets(self):
        with threadpool_limits(limits=1):
            a=m.direct(self.x,self.y)
            b=m.backprop(self.x,self.y)
        self.assertAlmostEqual(a.info["target"],b.info["target"],places=9)
        for fit in (a,b):
            actual=m.objective(m.hidden(self.x,fit.theta),self.y,fit.w,fit.theta)
            self.assertAlmostEqual(actual,fit.info["loss"],places=8)
            self.assertLessEqual(actual,fit.info["initial"])
            if fit.info["first"]:
                self.assertLessEqual(fit.info["first"]["loss"],fit.info["target"])
