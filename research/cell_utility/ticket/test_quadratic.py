from unittest import TestCase
import numpy as np
from .source import D,K
from .fit import bias,bp,digest,ridge,stats
from .quadratic import series,whiten,moments,per_class,decomposition,quadratic,PAIRS


class Operators(TestCase):
    def setUp(self):
        rng=np.random.default_rng(531)
        self.x=bias(rng.integers(-1,2,(600,D-1)))
        self.y=rng.integers(0,K,size=len(self.x))
        self.blocks=[(self.x[:90],self.y[:90]),(self.x[90:],self.y[90:])]

    def test_aggregates(self):
        g,t=stats(self.x,self.y)
        a=ridge(g,t)
        z=sum(per_class(x,y) for x,y in self.blocks)
        np.testing.assert_array_equal(g,z.sum(0))
        np.testing.assert_array_equal(t,z[:,-1,:].T)
        m=sum(moments(x,y,a) for x,y in self.blocks)
        np.testing.assert_allclose(m,moments(self.x,self.y,a),atol=1e-9,rtol=1e-9)

    def test_rayleigh(self):
        g,t=stats(self.x,self.y)
        b=whiten(g)
        cov=moments(self.x,self.y,ridge(g,t))[0]
        q,r=decomposition(cov,b)
        np.testing.assert_allclose(b.T@g[:,-1],0,atol=1e-9)
        np.testing.assert_allclose(r.T@(g+64*np.diag([1.]*(D-1)+[0.]))@r,np.eye(PAIRS),atol=1e-9)
        np.testing.assert_allclose(r.T@cov@r,np.diag(q),atol=1e-9)
        np.testing.assert_allclose(abs(q[0]),np.linalg.norm(b.T@cov@b,ord=2),atol=1e-9)
        self.assertTrue((r[np.argmax(abs(r),axis=0),np.arange(PAIRS)]>0).all())

    def test_shape_and_checkpoints(self):
        for arm in ("residual","class","random"):
            h,_=quadratic(self.blocks,arm)
            np.testing.assert_allclose(h[:-1,K:K+PAIRS],h[:-1,K+PAIRS:])
            np.testing.assert_allclose(h[-1,K:K+PAIRS]-h[-1,K+PAIRS:],2)
        seq=series(self.blocks,127)
        self.assertEqual(digest(bp(self.blocks,127)),digest(seq["127_bp8"][0]))
        self.assertEqual(len(seq),4)
