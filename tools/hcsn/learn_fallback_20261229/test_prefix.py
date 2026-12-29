"""Prefix tests on artificial streams independent of the empirical panels."""
import itertools
import math
from fractions import Fraction
import unittest
from guard import Guard
from prefix import aggregate,hedge_audit,checked_trajectory,np,verify,BUDGET


class GuardTest(unittest.TestCase):
    def test_exhaustive_endpoints(self):
        for values in itertools.product([0.,1.,None],repeat=5):
            g=Guard(BUDGET)
            balance=BUDGET
            for i,y in enumerate(values):
                a=[1/16,.125,.5,.75,15/16][i]
                p=1-a
                x=g.issue(a,p)
                for end in [0,1]:
                    self.assertLessEqual((Fraction(x)-end)**2-(Fraction(a)-end)**2,balance)
                if y is not None:
                    balance+=(Fraction(a)-int(y))**2-(Fraction(x)-int(y))**2
                g.settle(y)
                self.assertEqual(balance,g.balance())

    def test_zero_and_skips(self):
        g=Guard(0)
        for p in [1/16,.93,.333,.525,15/16]:
            self.assertEqual(g.issue(.5,p),.5)
            g.settle(None)
            self.assertEqual(g.balance(),0)
        g=Guard(BUDGET)
        v=g.issue(.5,.8)
        g.settle(None)
        self.assertEqual(g.issue(.5,.8),v)
        g.settle(1)
        self.assertGreater(g.balance(),BUDGET)

    def test_invalid(self):
        with self.assertRaises(ValueError):Guard(-1)
        g=Guard(1)
        with self.assertRaises(ValueError):g.settle(None)
        for z in (-1,0,1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):g.issue(.5,z)
        g.issue(.5,.7)
        with self.assertRaises(ValueError):g.issue(.7,.8)
        with self.assertRaises(ValueError):g.settle(2)
        self.assertEqual(g.balance(),1)
        g.settle(None)

    def test_nearest(self):
        a=np.full(3,.6)
        p=np.full(3,.3)
        y=np.ones(3)
        ok=np.ones(3,bool)
        out,_,_,_=checked_trajectory(a,p,y,ok,BUDGET)
        out[0]=math.nextafter(out[0],a[0])
        with self.assertRaisesRegex(ValueError,'nearest'):verify(a,p,y,ok,out,BUDGET)
        out[0]=p[0]
        with self.assertRaisesRegex(ValueError,'endpoint'):verify(a,p,y,ok,out,BUDGET)

    def test_fraction_and_subnormal(self):
        rng=np.random.default_rng(638)
        a,p,y=rng.uniform(1/16,15/16,(3,100))
        y[0]=math.nextafter(0.,1.)
        ok=np.ones(100,bool)
        for cap in [Fraction(1,3),Fraction(1,7),Fraction(1,2**200),0]:
            _,peak,_,_=checked_trajectory(a,p,y,ok,cap)
            self.assertLessEqual(peak,cap)

    def test_mixture(self):
        rng=np.random.default_rng(740)
        forecasts=rng.uniform(1/16,15/16,(601,5,7))
        y=rng.integers(0,2,(601,5)).astype(float)
        ok=rng.uniform(size=(601,5))>.25
        v=aggregate(forecasts,y,ok)
        self.assertTrue(hedge_audit(forecasts,y,ok,v)['verified'])
        y[~ok]=np.nan
        self.assertTrue(np.array_equal(v,aggregate(forecasts,y,ok)))
        y[332:]=1-y[332:]
        self.assertTrue(np.array_equal(v[:333],aggregate(forecasts,y,ok)[:333]))


if __name__=='__main__':unittest.main()
