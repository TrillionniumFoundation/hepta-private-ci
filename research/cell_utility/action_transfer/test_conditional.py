import unittest
import numpy as np
from .conditional import fit,simplex,choose,readout


class Separate(unittest.TestCase):
    def test_simplex(self):
        a = np.array([[-4.,-4.,-4.],[0.,2.,-1.],[.2,.4,-2.]])
        np.testing.assert_allclose(simplex(a),[[1/3]*3,[0,1,0],[.4,.6,0]])
        np.testing.assert_allclose(simplex(a+700),simplex(a))
        x = np.eye(2)
        w = np.array([[.5,.1,.9],[.61,.5,.5]])
        self.assertEqual(choose(x,(w,),"gate")[0].tolist(),[0,1])
        self.assertEqual(choose(x,(w,),"main")[0].tolist(),[0,0])

    def test_direct(self):
        rng = np.random.default_rng(8)
        x = rng.integers(-2,3,(140,15)).astype(np.float32)
        x[:,-1] = 1
        y = rng.integers(0,7,len(x))
        y[::4] = 0
        for mode in ("main","linear","same","combined"):
            m,c = fit(x,y,np.arange(len(x))%4,list(range(4)),42,mode)
            a = np.column_stack([np.tanh(x@m[0]),x]) if len(m)>1 else x.astype(np.float64)
            take = y>0
            if mode=="combined":
                w = readout(a.T@a,a.T@np.eye(7)[y])
            else:
                f = readout(a.T@a,a.T@take)
                b = a[take]
                w = np.column_stack([f,readout(b.T@b,b.T@np.eye(6)[y[take]-1])])
            self.assertEqual(c["missing"][0],6)
            np.testing.assert_allclose(m[-1],w,atol=1e-10)
