from unittest import TestCase
import numpy as np

from hint_readout import abstain_calibration,accept,fit,model,oas,parts,prior,variants
from pooled_edit import collect
from wide_edit import unit


class Support(TestCase):
    def setUp(self):
        rng=np.random.default_rng(127)
        self.x=unit(rng.normal(size=(17,12)))
        self.y=np.array([0]*9+[1]*2+[2]+[3]*5)
        self.p=unit(rng.normal(size=(4,12)))
        self.g=np.arange(17)

    def test_pairs_equal_class_weight(self):
        t=collect(self.x,self.y,self.p)
        def pairs(j):
            x=self.x[self.y==j]
            return np.mean([a@b for i,a in enumerate(x) for b in x[:i]])
        self.assertAlmostEqual(prior(t),max(0.,np.mean(list(map(pairs,[0,1,3])))))

    def test_rotation(self):
        q=np.linalg.qr(self.x[:12])[0]
        original=fit(self.x,self.y,self.p)
        rotated=fit(self.x@q,self.y,self.p@q)
        np.testing.assert_allclose(rotated.weight,original.weight@q,atol=1.e-12)

    def test_moment_shards(self):
        a,b=collect(self.x[:10],self.y[:10],self.p),collect(self.x[10:],self.y[10:],self.p)
        s=a.combine(b)
        t,g,op,m=parts(self.x,self.y,self.p)
        np.testing.assert_allclose(s.matrix("within"),g,atol=1.e-13)
        np.testing.assert_allclose(model(self.p,s,op,m["beta"]).weight,
                                   fit(self.x,self.y,self.p).weight,atol=1.e-13)
        self.assertGreater(np.linalg.eigvalsh(op).min(),0.)
        self.assertTrue(0<m["rho"]<=1)
        self.assertAlmostEqual(np.trace(g),np.trace(op))
        v,_=variants(self.x,self.y,self.p,self.x)
        np.testing.assert_array_equal(v["adaptive"],fit(self.x,self.y,self.p).act(self.x))

    def test_without_residual(self):
        rho,g=oas(np.zeros((7,7)),2)
        self.assertEqual(rho,1.)
        np.testing.assert_equal(g,np.eye(7))
        self.assertRaises(ValueError,fit,self.x[:4],np.arange(4),self.p)
        self.assertRaises(ValueError,fit,self.x[:-6],self.y[:-6],self.p)

    def test_grouped_calibration(self):
        x=np.vstack([self.x,self.x[0]])
        y=np.r_[self.y,1]
        g=np.r_[self.g,0]
        r=abstain_calibration(x,y,g)
        truth=[]
        for i in range(len(x)):
            a=max(x[i]@x[j] for j in range(len(x)) if g[j]!=g[i])
            b=max(x[i]@x[j] for j in range(len(x)) if g[j]!=g[i] and y[i]!=y[j])
            truth.append((a,b))
        rows=[]
        for c in np.unique(truth):
            h=sum(a>=c for a,b in truth)
            q=sum(b<c for a,b in truth)
            if h*5>=4*len(x):
                rows.append((h+q,q,c))
        v,q,t=max(rows)
        self.assertAlmostEqual(t,r["threshold"])
        self.assertEqual((v-q,q),(r["accepted"],r["rejected"]))
        self.assertTrue(accept(x,x,t).all())
        self.assertRaises(ValueError,abstain_calibration,x,y,np.zeros(len(x)))
