import unittest
import numpy as np
from .model import gradients,direct,predict,WIDTH,gram


class Methods(unittest.TestCase):
    def test_bp(self):
        # Directional finite differences include the bypass and both constant terms.
        rng = np.random.default_rng(7)
        x = rng.normal(size=(17,12))
        x[:,-1] = 1
        y = rng.integers(0,4,len(x))
        for skip in (False,True):
            b = rng.normal(size=(12,WIDTH))*.125
            w = rng.normal(size=(WIDTH+(12 if skip else 1),4))*.125
            u = rng.normal(size=b.shape)
            v = rng.normal(size=w.shape)
            def ce(t):
                z = np.tanh(x@(b+t*u))@(w+t*v)[:WIDTH]
                z += (x if skip else x[:,-1:])@(w+t*v)[WIDTH:]
                return np.mean(np.logaddexp.reduce(z,axis=1)-z[np.arange(len(y)),y])
            g,h = gradients(x,y,b,w,skip)
            slope = np.sum(g*u)+np.sum(h*v)
            self.assertAlmostEqual((ce(1e-6)-ce(-1e-6))/2e-6,slope,places=7)

    def test_aggregation(self):
        rng = np.random.default_rng(2)
        x = rng.integers(-2,3,(48,7)).astype(np.float32)
        x[:,-1] = 1
        y = rng.integers(0,3,len(x))
        group = np.arange(len(x))%4
        a,b,_ = gram(x,np.eye(3)[y],group,[0,1,2,3])
        np.testing.assert_equal(a,x.T@x)
        np.testing.assert_equal(b,x.T@np.eye(3)[y])
        for kind in ("linear","random","only","joint"):
            model,_ = direct(x,y,group,[0,1,2,3],41,kind)
            other,_ = direct(x,y,group,[3,2,1,0],41,kind)
            np.testing.assert_equal(predict(x,model),predict(x,other))
            for u,v in zip(model,other,strict=True):
                np.testing.assert_allclose(u,v,atol=1e-9)
