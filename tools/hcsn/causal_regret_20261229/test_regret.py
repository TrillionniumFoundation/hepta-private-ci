"""Small exact proofs by enumeration and intentionally adverse sequences."""
import unittest
from copy import deepcopy
from fractions import Fraction as F
import math
import numpy as np
from reserve import Reserve
from mix import Adaptive


def probabilities(values):
    x=[F.from_float(float(r)) for r in values]
    return [p/sum(x) for p in x]


class Exact(unittest.TestCase):
    def test_enumerate(self):
        # Tiny denominators exercise every ceiling and overspend edge.
        def descend(r,past,discount,depth):
            if depth==0:
                return
            bank=np.array([[1,2,4],[7+r.t,3,2],[2,20,1]],dtype=float)
            prior=deepcopy(r.wallet)
            mass,_=r.prepare(bank,np.array([1e-300,1.,1e-290]))
            v=F(r.base*r.t**2-1,r.base*r.t**2)
            z=F(r.base*(r.t+1)**2-1,r.base*(r.t+1)**2)
            updated=discount*v*z
            for y,q in enumerate(probabilities(mass)):
                step=[probabilities(row)[y]/q for row in bank]
                child=deepcopy(r)
                child.reveal(y)
                ratio=[a*b for a,b in zip(step,past,strict=True)]
                for i,u in enumerate(child.wallet):
                    funded=F(u,child.capacity(child.t))
                    self.assertGreaterEqual(funded,F(prior[i],r.capacity(r.t))*v*z*step[i])
                    self.assertGreaterEqual(funded,F(1,2*r.k)*updated*ratio[i])
                    self.assertLessEqual(funded,1)
                descend(child,ratio,updated,depth-1)
        for bits in (1,3,40):
            descend(Reserve(3,3,bits),[F(1)]*3,F(1),5)

    def test_order(self):
        p=np.full((2,2),.5)
        r=Reserve(2,2)
        with self.assertRaises(ValueError):
            r.reveal(0)
        for a in (0,-1,np.nan,np.inf):
            with self.assertRaises(ValueError):
                r.prepare([[.5,a],[.25,.75]],p[0])
        x,_=r.prepare(p,p[0])
        before=deepcopy(r.pending)
        p[:]=.01
        self.assertEqual(before,r.pending)
        self.assertEqual(sum(x),2*r.capacity(r.t))
        with self.assertRaises(ValueError):
            r.reset()
        with self.assertRaises(ValueError):
            r.prepare(p,p[0])
        for y in (True,1.0,-1,2):
            with self.assertRaises(ValueError):
                r.reveal(y)
        r.reveal(1)
        with self.assertRaises(ValueError):
            r.reveal(1)

    def test_adversarial(self):
        # Always consume the outcome least favoured against one rotating expert.
        rng=np.random.default_rng(31)
        r=Reserve(12)
        sums=np.zeros(r.k)
        for i in range(1700):
            p=np.exp(rng.uniform(-300,0,(12,6)))
            p/=p.sum(1,keepdims=True)
            q,_=r.prepare(p,1/p[i%12])
            y=int(np.argmax([v/(a/sum(q)) for v,a in zip(p[i%12],q,strict=True)]))
            sums+=np.log(p[:,y])-math.log(q[y]/sum(q))
            r.reveal(y)
            self.assertLessEqual(sums.max(),r.bound()+1e-8)

    def test_independent(self):
        # A current label may affect the following offer only.
        from stream import Field
        f=Field('0.1B')
        rng=np.random.default_rng(7)
        a=Adaptive(12,f)
        b=Adaptive(12,f)
        p=rng.dirichlet(np.ones(6),12)
        r0,r1=Reserve(12),Reserve(12)
        q0,_=a.predict(4,p)
        q1,_=b.predict(4,p)
        self.assertEqual(r0.prepare(p,q0),r1.prepare(p,q1))
        for event in (r0,a):
            event.reveal(1)
        for event in (r1,b):
            event.reveal(0)
        self.assertFalse(np.array_equal(a.W,b.W))
        self.assertNotEqual(r0.wallet,r1.wallet)
        a.new_file()
        self.assertEqual(a.file.max(),0)
        self.assertNotEqual(a.local[4].min(),0)
        self.assertEqual(a.W.shape,(12,1025))
        self.assertLess(abs(a.W.astype(float)@a.H.astype(float).T[:,:32]-a.target.T).max(),1e-5)


if __name__=='__main__':
    unittest.main()
