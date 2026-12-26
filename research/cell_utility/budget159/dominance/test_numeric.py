from fractions import Fraction as F
from itertools import product
from unittest import TestCase
import numpy as np
from ..measure import empirical
from .bounds import bounds,gates,resampled
from .score import lower_shortfall,preferred


class Exact:
    @staticmethod
    def metrics(p,c,eta):
        m = sum(v*k for k,v in p.items())
        # Independent minimization at all atoms of loss.
        risk = min(q+20*sum(v*max(0,-k-q) for k,v in p.items()) for q in (-x for x in p))
        return dict(mean=m,pooled_CVaR95=risk,calls=c,J=m-risk/4-c/100)


def pmf(vals,calls=1):
    p = {k:F(vals.count(k),len(vals)) for k in set(vals)}
    return dict(payoff=p,mean=sum(k*v for k,v in p.items()),calls=F(calls))


class Tests(TestCase):
    def test_integral(self):
        options = [pmf(list(v)) for v in product(range(-1,2),repeat=3)]
        for a,b in product(options,repeat=2):
            diff = lambda x,t:sum(p*max(t-k,0) for k,p in x["payoff"].items())
            ok = all(diff(a,t)>=diff(b,t) for t in (-2,-1,0,1,2))
            self.assertEqual(lower_shortfall(a,b),ok)
        self.assertFalse(preferred(pmf([0]),pmf([-1,3])))
        self.assertFalse(preferred(pmf([0]),pmf([3],2)))
        self.assertTrue(preferred(pmf([-2,1],2),pmf([0])))

    def test_error_box(self):
        pool = [pmf([j,j+1,-j],F(3*j+1,3)) for j in range(1,6)]
        total = {k:sum(row["payoff"].get(k,F(0)) for row in pool)/5 for k in range(-5,7)}
        exact = Exact.metrics(total,sum(row["calls"] for row in pool)/5,1)
        for k,(lo,hi) in bounds(pool,Exact).items():
            self.assertLessEqual(lo,exact[k])
            self.assertLessEqual(exact[k],hi)
        self.assertTrue(all(gates(bounds([pmf([-2],2)],Exact),bounds([pmf([0])],Exact)).values()))
        self.assertFalse(gates(bounds(pool,Exact),bounds(pool,Exact))["J"])
        self.assertFalse(gates(bounds(pool,Exact),bounds(pool,Exact))["mean"])

    def test_quantile(self):
        rng = np.random.default_rng(922)
        pool = [pmf(rng.integers(-2,3,size=43).tolist(),i+1) for i in range(7)]
        w = rng.multinomial(7,np.full(7,1/7),size=129)/7
        numeric = resampled(pool,w)
        for k,v in empirical(pool,w).items():
            np.testing.assert_allclose(numeric[k],v,rtol=0,atol=2.e-14)
