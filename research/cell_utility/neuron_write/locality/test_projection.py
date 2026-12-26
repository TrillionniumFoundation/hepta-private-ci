from itertools import product
from math import exp
from unittest import TestCase
import numpy as np
from .project import project


def prob(z):
    raw = np.exp(z-z.max())
    return raw/raw.sum()


def search(p,t,m):
    c = exp(m)
    ids = [j for j in range(len(p)) if j!=t]
    answer = None
    for mask in product([0,1],repeat=len(ids)):
        active = [j for j,f in zip(ids,mask,strict=True) if f]
        a = (p[t]+p[active].sum())/(c+len(active))
        if all((p[j]>=a-1.e-12 if f else p[j]<=a+1.e-12) for j,f in zip(ids,mask,strict=True)):
            q = p.copy()
            q[active] = a
            q[t] = c*a
            if answer is not None:
                np.testing.assert_allclose(q,answer,atol=1.e-11)
            answer = q
    if answer is None:
        raise ValueError("no feasible active set")
    return answer


class Distribution(TestCase):
    def test_all_sets(self):
        gen = np.random.default_rng(123)
        for n in range(2,10):
            for m in (0,.25,1,3):
                for z in (np.zeros(n),gen.normal(size=n),gen.integers(-4,5,n).astype(float)):
                    t = int(gen.integers(n))
                    out,_ = project(z,t,m)
                    np.testing.assert_allclose(prob(out),search(prob(z),t,m),atol=1.e-12)
                    self.assertGreaterEqual(out[t]+1.e-13,np.delete(out,t).max()+m)

    def test_convex(self):
        from scipy.optimize import minimize
        rng = np.random.default_rng(19)
        for n in (3,5,9,14):
            for m in (.2,1,2):
                z = rng.uniform(-1,1,n)
                t = int(rng.integers(n))
                p = prob(z)
                out,_ = project(z,t,m)
                right = prob(out)
                mat = -exp(m)*np.delete(np.eye(n),t,axis=0)
                mat[:,t] = 1.
                init = np.ones(n)
                init[t] = 2*exp(m)
                def loss(x):
                    return -p@np.log(x)
                cons = [dict(type="eq",fun=lambda x:x.sum()-1,jac=lambda x:np.ones(n)),
                        dict(type="ineq",fun=lambda x:mat@x,jac=lambda x:mat)]
                ans = minimize(loss,init/init.sum(),method="SLSQP",jac=lambda x:-p/x,
                               bounds=[(1.e-9,1)]*n,constraints=cons,options=dict(ftol=1.e-12,maxiter=500))
                self.assertTrue(ans.success,ans.message)
                self.assertLess(abs(ans.fun-loss(right)),1.e-9)
                np.testing.assert_allclose(ans.x,right,atol=1.e-6)

    def test_wide(self):
        for n in (13,60,50277):
            x = np.zeros(n)
            y,count = project(x,0)
            self.assertEqual(count,n-1)
            self.assertAlmostEqual(y[0]-y[1],1)
            self.assertAlmostEqual(np.exp(y).sum(),float(n),places=8)
        for row,t,m in (([0,1],2,1),([0,np.nan],0,1),([0,1],0,-1),([0,-2000],1,2)):
            with self.assertRaises(ValueError):
                project(row,t,m)
