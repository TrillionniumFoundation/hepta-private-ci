import unittest
import numpy as np
from .log_projection import aggregate,central,EPS,first,transform
from .model import readout


class Two(unittest.TestCase):
    def test_singular_and_constant(self):
        rng = np.random.default_rng(7123)
        for d,n in [(8,250),(68,22)]:
            v = rng.normal(size=(n,d))
            x = np.column_stack((v,v[:,0],np.ones(n)))
            y = np.arange(n)%5
            ids = np.arange(n)%8
            k = np.eye(5)[y]
            r = readout(x.T@x,x.T@k)
            for e in EPS.values():
                raw = np.log(np.maximum(x@r,0)+e)
                pred = x@readout(x.T@x,x.T@raw)
                z,meta = aggregate(x,y,ids,e)
                self.assertEqual(meta["second_up"],8*(d+2)*4*8)
                np.testing.assert_allclose(z,central(x,y,e),atol=1e-10)
                np.testing.assert_allclose(x@z,pred-pred.mean(axis=1,keepdims=True),atol=1e-10)
                np.testing.assert_allclose(z.sum(axis=1),0,atol=1e-10)

    def test_endpoints(self):
        x = np.ones((6,1))
        y = np.array([0,0,0,0,1,2])
        u = central(x,y,1/31)
        self.assertEqual(u.argmax(),0)
        self.assertAlmostEqual(u[0,1],u[0,2])
        with self.assertRaises(ValueError):
            transform(x,0.)
        with self.assertRaises(ValueError):
            aggregate(x*0,y,y,1.)

    def test_common_right(self):
        x = np.arange(8.).reshape(4,2)
        x[:,-1] = 1.
        y = np.ones((4,1))
        _,m = first(x.T@x,x.T@y)
        np.testing.assert_allclose(x@m,y,atol=1e-13)
