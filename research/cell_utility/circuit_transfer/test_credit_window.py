from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from credit_replay import Controller,LEARN,SHADOW,run
import credit_window as c


class Rank(unittest.TestCase):
    def test_bijection(self):
        for k in range(1,6):
            for s in range(5):
                result = set()
                for x in product(range(s+1),repeat=k):
                    if min(x):
                        continue
                    value = c.rank(x,s)
                    self.assertEqual(tuple(c.unpack(value,s,k)),x)
                    result.add(value)
                self.assertEqual(result,set(range((s+1)**k-s**k)))

    def test_capacity(self):
        a = c.Ledger([0]*15)
        for i in range(64):
            a.record(i,i,[1]+[0]*14)
        self.assertEqual(len(a.data),265)
        self.assertEqual(len(a.view()[2]),64)
        for i in range(64):
            a.erase(i)
            a.erase(i)
        self.assertEqual(a.view(),(64,2**64-1,{}))
        for j in range(1,65):
            self.assertLessEqual(2+c.width(j),4*j)

    def test_reject_encoding(self):
        h = bytes([2])+bytes(8)
        for z in (b"",bytes([65])+bytes(8),h+b"x",h+bytes([1,2,0]),
                  h+bytes([1,1,255,255]),h+bytes([1,1,0,0]),
                  bytes([1,1])+bytes(7)+bytes([0,1,1,0])):
            with self.assertRaises(ValueError):
                c.decode(z)

    def test_order_and_state(self):
        live = c.Ledger([0]*15)
        for i in range(4):
            live.record(i,i%2,[int(j==i%2) for j in range(15)])
        live.erase(1)
        self.assertEqual(live.next(4,1),None)
        live.record(4,1,None)
        self.assertEqual(live.next(5,0),0)
        with self.assertRaises(ValueError):
            live.record(4,0,[0]*15)
        old = live.data
        live.close()
        self.assertFalse(any(old))


class Lease(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.now = 10
        self.host = Controller(Path(self.temp.name)/"host","airline",create=True,clock=lambda:self.now)
        self.addCleanup(self.host.close)
        self.key = "2"*64
        self.p,self.q = [self.host.grant(self.key,k,until=20,approved=True) for k in (LEARN,SHADOW)]
        self.weights = np.zeros((15,2,65,15),np.int64)
        self.weights[0,:,64,1] = 1
        self.prior = [1]+[0]*14
        self.x = (0,)*64

    def session(self):
        return c.LocalWindow(self.host,self.key,self.p,self.q,0,self.weights,self.prior,approve_scoring=True)

    def test_missing_or_swapped(self):
        with self.assertRaises(ValueError):
            c.LocalWindow(self.host,self.key,self.p,self.q,0,self.weights,self.prior)
        self.p,self.q = self.q,self.p
        with self.assertRaises(PermissionError):
            self.session()

    def test_between_events(self):
        w = self.session()
        self.assertEqual(w.predict(0,0,lambda:self.x),(0,1))
        temp = w.ticket[2]
        self.assertTrue(self.host.revoke(self.p))
        with self.assertRaises(PermissionError):
            w.observe(0,0,lambda:self.fail("label supplier called"))
        self.assertFalse(any(temp) or any(w.ledger.data))

    def test_expires_during(self):
        w = self.session()
        w.predict(0,1,lambda:self.x)
        def label():
            self.now = 20
            return 1
        with self.assertRaises(PermissionError):
            w.observe(0,1,label)
        self.assertIsNone(w.ticket)
        self.assertFalse(any(w.ledger.data))
        with self.assertRaises(PermissionError):
            w.predict(1,1,lambda:self.fail("supplier called"))

    def test_expire_before(self):
        w = self.session()
        w.predict(0,1,lambda:self.x)
        w.observe(0,1,lambda:1)
        prior = w.ledger.data
        self.now = 21
        with self.assertRaises(PermissionError):
            w.predict(1,2,lambda:self.fail("expired"))
        self.assertFalse(any(prior))

    def test_skip_withdrawn(self):
        w = self.session()
        w.predict(0,1,lambda:self.x)
        old = w.ticket[2]
        w.erase(1)
        self.assertFalse(any(old))
        self.assertIsNone(w.predict(0,1,lambda:self.fail("withdrawn")))
        self.assertEqual(w.predict(1,2,lambda:self.x),(0,1))
        with self.assertRaises(ValueError):
            w.predict(1,2,lambda:self.fail("duplicate"))
        self.assertFalse(any(w.ledger.data))

    def test_repeated(self):
        w = self.session()
        w.predict(0,0,lambda:self.x)
        w.observe(0,0,lambda:1)
        with self.assertRaises(ValueError):
            w.observe(0,0,lambda:self.fail("twice"))
        self.assertFalse(any(w.ledger.data))


class Replay(unittest.TestCase):
    @unittest.skipUnless(os.getenv("TAU"),"requires public archives")
    def test_actual(self):
        z = run(Path(os.environ["TAU"]))
        self.assertEqual(z,json.loads(Path(__file__).with_name("credit_replay.json").read_text()))


if __name__=="__main__":
    unittest.main()
