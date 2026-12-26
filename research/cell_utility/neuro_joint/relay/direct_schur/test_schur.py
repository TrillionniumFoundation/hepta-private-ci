from fractions import Fraction as F
from unittest import TestCase

import numpy as np

from ..direct_history.wire import stats
from ..direct_line.dyadic import prepare
from ..direct_stream.test_stream import synthetic
from .exact import P,REPLY,decode,encode,interval,loss,norm,projected
from .project import EXTRA,choose,model
from .run import simulate


class Joint(TestCase):
    def test_enclosures(self):
        values = [F(-127,32),F(1,64),F(3,64),F(-1,64)]+[F(0)]*13+[F(-1,3),F(2,7)]
        raw = encode(values)
        center,radius = decode(raw)
        self.assertEqual(len(raw),27)
        self.assertEqual(center[:4],[F(-127,32),0,F(1,16),0])
        self.assertTrue(all(abs(a-b)<=r for a,b,r in zip(values,center,radius,strict=True)))
        for blob in (raw[:-1],raw[:2]+bytes([128])+raw[3:],REPLY.pack(0,*([0]*P),1.,-1.)):
            with self.assertRaises(ValueError):
                decode(blob)

    def test_analytic(self):
        rng = np.random.default_rng(43572)
        a = np.zeros((39,321))
        a[:,0] = 1.
        a[:,1:P] = rng.integers(0,2,(39,P-1))
        a[:,65:70] = rng.integers(-4,4,(39,5))/8.
        v = np.zeros(256)
        v[:5] = [.125,.0625,.25,-.25,.5]
        y = rng.integers(0,2,39).astype(float)
        rows = prepare(a,y)
        terms = projected(rows,v)
        t = a[:,65:]@v
        self.assertTrue(np.array_equal(np.asarray(terms,float),np.r_[a[:,:P].T@t,t@y,t@t]))
        b = (a[:,:P].T@a[:,:P]+4.*np.eye(P)).astype(int)
        q = (a[:,:P].T@y).astype(int)
        initial = np.zeros(P)
        initial[0] = .5
        beta = rng.integers(-10,10,P)/64.
        exact = loss([rows],model(beta,v,.625))-loss([rows],model(initial,v,1.))
        lo,hi = interval(b,q,norm(v),initial,beta,.625,*decode(encode(terms)))
        self.assertLessEqual(lo,exact)
        self.assertGreaterEqual(hi,exact)
        self.assertEqual(interval(b,q,norm(v),initial,beta,.625,terms,[F(0)]*(P+2)),
                         (exact,exact))

    def test_zero(self):
        a = np.ones((3,P))
        state = stats(a,np.ones(len(a)))
        coeff = np.zeros(P)
        candidates,decision,bounds,_ = choose(state,coeff,np.zeros(256),
                                               [F(0)]*(P+2),[F(0)]*(P+2))
        self.assertFalse(decision["valid"])
        self.assertFalse(decision["take"])
        self.assertEqual(bounds,(0,0))
        self.assertEqual(candidates["guard"][1],1.)

    def test_owners(self):
        data = synthetic()
        projected,_ = simulate(data,"common","diagonal")
        prior,_ = simulate(data,"original","diagonal")
        self.assertTrue(all(r["events"] for r in projected))
        for i,r in enumerate(projected):
            self.assertFalse(any(v["harm"] for v in r["events"]))
            self.assertEqual(sum(r["cost"].values()),sum(v[2] for v in r["ledger"]))
            self.assertEqual(r["ledger"][0][1],prior[i]["ledger"][0][1]+EXTRA)
