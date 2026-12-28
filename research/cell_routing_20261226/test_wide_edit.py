"""Independent checks of quadratic feature map and the inherited residual gradient."""
import unittest
from itertools import product
import numpy as np

import wide_edit as w
from menu_direct import winner,decision


def expand(v,r):
    z=(v[:,:,None]*v[:,None,:]).reshape(len(v),-1)
    return np.hstack([np.sqrt(1-r)*v,np.sqrt(r)*z])


class Wide(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(12040)
        self.u=w.unit(rng.normal(size=(53,9)))
        self.p=w.unit(rng.normal(size=(7,9)))
        self.x=w.unit(rng.normal(size=(257,9)))
        self.y=rng.integers(0,6,size=len(self.u))
        self.labels=rng.integers(0,7,size=len(self.x))

    def test_expanded(self):
        u,p,x,y=self.u,self.p,self.x,self.y
        prior=x@p.T
        for r,b,a in product(w.POWER,w.SMOOTH,w.MIX):
            t=w.direct(u,y,p,(r,b,a))
            directions=b*expand(p,r)
            for j,v in zip(y,expand(u,r),strict=True):
                directions[j]+=v
            ref=a*prior+(1-a)*(expand(x,r)@w.unit(directions).T)
            np.testing.assert_allclose(t.scores(x),ref,rtol=0,atol=2e-14)
            z=decision(prior,ref,np.bincount(y,minlength=len(p)),None)[0]
            np.testing.assert_array_equal(t.act(x),z)

    def test_grid_agrees_with_refits(self):
        data=(self.u,self.y,self.p)
        q=w.choose(*data,self.x,self.labels)
        for name,f in (("edit",w.direct),("bp",w.gradient)):
            for row in q["grids"][name]:
                guess=f(*data,row["params"]).act(self.x)
                self.assertEqual(row["hits"],int((guess==self.labels).sum()))

    def test_no_support_and_validation(self):
        u,p,x=self.u,self.p,self.x
        y=np.zeros(len(u),int)
        for f,params in ((w.direct,(.5,.5,0)),(w.gradient,(0,16,4))):
            t=f(u,y,p,params)
            np.testing.assert_array_equal(t.act(x),winner(x@p.T))
            for invalid in (y-1,y+len(p),y.astype(float),y[:-1]):
                with self.assertRaises(ValueError):
                    f(u,invalid,p,params)
        with self.assertRaises(ValueError):
            w.unit(np.zeros((2,4)))
        with self.assertRaises(ValueError):
            w.direct(u,y,p*2,(0,1.,0))

    def test_gradient_direction(self):
        rng=np.random.default_rng(894)
        x=w.bp_rows(self.u)
        hot=np.eye(len(self.p))[self.y]
        b=4*self.u@self.p.T
        for width in w.HIDDEN:
            net=w.network(x.shape[1],len(self.p),width)
            net.reach(x,b,hot,2)
            def loss():
                z=net.scores(x,b)
                return np.mean(np.log(np.exp(z).sum(axis=1))-(z*hot).sum(axis=1))
            for v,g in zip(net.params,net.gradients(x,b,hot),strict=True):
                delta=rng.normal(size=v.shape)
                eps=1e-6
                saved=v.copy()
                v[:]=saved+eps*delta
                a=loss()
                v[:]=saved-eps*delta
                c=loss()
                v[:]=saved
                self.assertAlmostEqual((a-c)/(2*eps),float(np.sum(delta*g)),places=7)
