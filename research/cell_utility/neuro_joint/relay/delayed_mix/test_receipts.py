from itertools import product
from math import nextafter
from unittest import TestCase

import numpy as np

from .ledger import CAP,D,Ledger,UNIT,actual,endpoints,project,scaled
from .replay import MODES,Session,counterexample,due,evaluate,predict


def snapshot(s):
    def state(book):
        return book.active,book.reserved,book.balance,book.settled,dict(book.waiting),set(book.done),book.checks
    return (state(s.guard),state(s.zero),s.total.tobytes(),{k:v.tobytes() for k,v in s.expert.items()},
            dict(s.clock),s.peak)


class Bills(TestCase):
    def test_limits(self):
        vals = [0.,nextafter(0.,1.),nextafter(.5,0.),.5,nextafter(.5,1.),nextafter(1.,0.),1.]
        self.assertEqual(scaled(vals[1]),1)
        self.assertEqual(scaled(1.),D)
        for p,q,b in product(vals,vals,(0,1,3,UNIT//50,UNIT)):
            s = project(p,q,b)
            if not b:
                self.assertEqual(s,q)
            if p!=q:
                self.assertGreater(max(endpoints(scaled(p),scaled(q))),0)
            for y in (0,1):
                self.assertLessEqual(actual([s],[q],np.array([y])),b)
        for x in (-.1,np.inf,np.nan,1.001):
            with self.assertRaises(ValueError):
                project(x,.5,1)

    def test_refunds(self):
        s = Session()
        x = np.array([[1.,1.,0.],[0.,0.,1.]])
        s.issue(1,x)
        s.issue(2,x)
        s.acknowledge(2,np.array([1,0]))
        original = snapshot(s)
        for k,y in ((1,np.ones(1)),(1,np.zeros(3)),(1,np.full(2,-1)),(1,np.zeros((2,1))),
                    (1,np.array([1.,np.nan])),(2,np.ones(2)),(3,np.ones(2)),(True,np.ones(2))):
            with self.assertRaises(ValueError):
                s.acknowledge(k,y)
            self.assertEqual(snapshot(s),original)
        for k in (1,2):
            with self.assertRaises(ValueError):
                s.issue(k,x)
            self.assertEqual(snapshot(s),original)
        s.acknowledge(1,np.zeros(2))
        self.assertEqual(s.guard.settled+s.guard.balance,CAP)
        self.assertFalse(s.guard.waiting)

    def test_exactness(self):
        p = [.3,.91,.64,.49999]
        q = [.87,.49999,.34,.01]
        for labels in product((0,1),repeat=4):
            book = Ledger()
            reserve = book.reserve(0)
            self.assertEqual(reserve+book.balance,CAP)
            s = book.deliver(0,p,q)
            upper = book.waiting[0][-1]
            oracle = max(actual(s,q,np.array(v)) for v in product((0,1),repeat=4))
            self.assertEqual(oracle,upper)
            delta = book.receive(0,np.array(labels))
            self.assertEqual(book.balance,CAP-delta)
            self.assertLessEqual(delta,upper)

    def test_schedules(self):
        x = np.tile(np.array([1.,1.,0.]),(18,1))
        ids = np.repeat(np.arange(6),3)
        ix = [np.flatnonzero(ids==i) for i in range(6)]
        for mode in MODES:
            fetched = []
            def read(i):
                fetched.append(i)
                return np.ones(3)
            _,audit,s = predict(x,ix,mode,read)
            self.assertEqual(fetched,[i for _,i in sorted((due(k,mode),k) for k in range(6)
                                                          if due(k,mode) is not None)])
            self.assertEqual(audit["received"]+audit["missing"],6)
            self.assertEqual(s.guard.cap,CAP)
            r,_ = evaluate(x,np.zeros(len(ids)),ids,"forward",mode)
            self.assertFalse(r["scores"]["guard"]["over"])
            self.assertEqual(r["scores"]["zero"],r["scores"]["reference"])
        self.assertTrue(counterexample()["scores"]["prior"]["over"])

    def test_unreleased_labels(self):
        x = np.tile(np.array([1.,1.,0.]),(6,1))
        ix = [np.array([k]) for k in range(6)]
        a,_,_ = predict(x,ix,"reordered",lambda i:np.array([1.]))
        b,_,_ = predict(x,ix,"reordered",lambda i:np.array([0. if i==0 else 1.]))
        for i in range(4):
            for k in a[i]:
                np.testing.assert_array_equal(a[i][k],b[i][k])
        self.assertFalse(np.array_equal(a[4]["plain"],b[4]["plain"]))
