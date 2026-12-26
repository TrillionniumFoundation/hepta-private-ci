from fractions import Fraction as F
import importlib.util
from unittest import TestCase,skipUnless
import numpy as np
from . import matrix as a
from .envelope import enclose,integers
from ..incremental.test_pool import pmf,Direct


def batches():
    r = [F(-1),F(0),F(2)]
    return {0:[(0,pmf(r,[1,0,19])),(1,pmf(r,[0,1,0]))],
            5:[(1,pmf(r,[1,18,1],F(5)))],6:[(0,pmf(r,[0,1,0],F(0)))]}


class Gradient(TestCase):
    def test_dense(self):
        m,r,c = a.dense(batches())
        np.testing.assert_allclose(m,[[.025,.5,.475],[.05,.45,.5],[.025,.95,.025]])
        np.testing.assert_allclose(c,[1.5,3.25,2.5])
        for i,v in enumerate(a.pure(m,r,c)):
            full = enclose(batches(),np.eye(3)[i])
            self.assertAlmostEqual(v,float(full["J"][0]),14)

    def test_non_unit_and_tiny(self):
        for w in ((.5,1.,2.),(.1,.2,1e-90),(0.,1.,0.)):
            wt = integers(w)
            box = enclose(batches(),w)
            rows = {}
            calls = F()
            prob = {F(-1):F(),F():F(),F(2):F()}
            for k,updates in zip(wt,batches().values()):
                rows.update(updates)
                for row in rows.values():
                    fraction = F(k,2*sum(wt))
                    calls += row["calls"]*fraction
                    for v,p in row["payoff"].items():
                        prob[v] += p*fraction
            exact = Direct.metrics(prob,calls,1)
            for k,(l,h) in box.items():
                self.assertTrue(l<=exact[k]<=h)

    def test_mixing_can_cost(self):
        # The worse component supplies all of the mixed lower tail.
        p = {0:[(0,pmf([F(0)],[1]))],1:[(0,pmf([F(1)],[1]))]}
        np.testing.assert_allclose(a.pure(*a.dense(p)),[-.015,1.235])
        self.assertLess(enclose(p,[1,1])["J"][1],F(6,10))

    @skipUnless(importlib.util.find_spec("torch"),"requires CPU torch")
    def test_derivative(self):
        import torch as t
        d = a.tensor(a.dense(batches()))
        z = t.tensor([1.,2.,-1.],dtype=t.float64,requires_grad=True)
        value,w,g = a.objective(t,d,z)
        value.backward()
        s = d[0]@g-d[2]/100
        t.testing.assert_close(z.grad,w*(s-w@s),atol=2e-15,rtol=0)
        for i,h in enumerate(t.eye(3,dtype=t.float64)*1e-5):
            diff = (a.objective(t,d,z+h)[0]-a.objective(t,d,z-h)[0])/2e-5
            self.assertAlmostEqual(diff.item(),z.grad[i].item(),9)
        np.testing.assert_allclose(float(value.detach()),float(enclose(batches(),w.detach())["J"][0]))
