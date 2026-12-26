import unittest
import numpy as np

from compact import D,Q,moments, q48_bytes, rls_block, solve, system
from optimizers import loss_grad


class TestCompact(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.x = rng.integers(0,2,(48,D),dtype=np.uint8)
        self.x[:,-1] = 1
        self.y = rng.integers(0,4,len(self.x))

    def test_exact_q48(self):
        m = moments(self.x,self.y,4)
        raw = q48_bytes(m,4)
        self.assertEqual(len(raw),16*(D+4)*D)
        a = self.x.astype(object)*Q
        b = np.eye(4,dtype=int)[self.y].astype(object)*Q
        want = np.vstack((a.T @ a, b.T @ a)).ravel().tolist()
        got = [int.from_bytes(raw[j:j+16],"little",signed=True) for j in range(0,len(raw),16)]
        self.assertEqual(got,want)
        self.assertEqual(got[D*D-1],len(a)*Q*Q)

    def test_add_remove(self):
        a = moments(self.x[:20],self.y[:20],4)
        b = moments(self.x[20:],self.y[20:],4)
        merged = moments(self.x,self.y,4)
        np.testing.assert_array_equal(merged-b,a)
        inv = np.linalg.inv(system(a)[0])
        p,w = rls_block(inv,solve(a),self.x[20:],self.y[20:])
        np.testing.assert_allclose(p,np.linalg.inv(system(merged)[0]),atol=1e-13)
        np.testing.assert_allclose(w,solve(merged),atol=1e-13)

    def test_gradient(self):
        rng = np.random.default_rng(1)
        x,y = self.x[:5].astype(float),np.eye(4)[self.y[:5]]
        params = [rng.normal(size=shape) for shape in ((D,4),(D,6),(6,4))]
        loss,grad = loss_grad(x,y,params)
        self.assertGreater(loss,0)
        for j in range(3):
            diff = [np.zeros_like(w) for w in params]
            diff[j] = rng.normal(size=params[j].shape)
            def value(e):
                return loss_grad(x,y,[a+e*d for a,d in zip(params,diff,strict=True)])[0]
            actual = (value(1e-6)-value(-1e-6))/(2e-6)
            self.assertAlmostEqual(actual, (grad[j]*diff[j]).sum(), places=4)

    def test_bad_bias_and_shape(self):
        x = self.x.copy()
        x[0,-1] = 0
        with self.assertRaises(ValueError):
            moments(x,self.y,4)
        with self.assertRaises(ValueError):
            moments(self.x[:,:-1],self.y,4)
        with self.assertRaises(ValueError):
            moments(self.x,self.y,17)
