"""Synthetic streaming tests, including the historical compact.RoleEditor methods."""
import math
import sys
import unittest
from unittest.mock import patch
import numpy as np

from role import HERE, Kernel, MAX, LIMIT, EMPTY, FRAME, ROW, Q, Selector, reference
sys.path.insert(0, str(HERE.parent / "causal_hialex_online_20261229"))
import compact


class Scripted:
    """Each call supplies two banks of nine complete, causal byte laws."""
    def __init__(self, prefix, weights):
        self.index = -1
        self.seed = prefix[0]
        self.ready = False

    def observe(self, y):
        if self.index >= 0 and not self.ready:
            raise AssertionError("not scored")
        self.index += 1
        self.previous = y
        self.ready = False

    def experts(self):
        if self.ready:
            raise AssertionError("duplicate prediction")
        role = (self.index + self.previous + self.seed) % 8
        raw = (1+(np.arange(9*256).reshape(9,-1)*11 + self.previous +
                  self.seed*7 + 29*self.index) % 263).astype("d")**3
        laws = raw/raw.sum(axis=1, keepdims=True)
        self.current = (role,laws)
        self.ready = True
        return role, (laws,laws[:,::-1])


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.op = Kernel()

    def test_exact_all_remainders_roles_and_magnitude(self):
        for tag in range(8):
            for base in (0,MAX-100):
                for offset in range(100):
                    state = ROW.pack(*([base+offset]*9))*8
                    event = FRAME.pack(tag,0,1,2,3,4,5,6,7,LIMIT)
                    self.assertEqual(self.op(state,event),reference(state,event))
            high = ROW.pack(*([MAX]*9))*8
            event = FRAME.pack(tag,*([LIMIT]*9))
            actual = self.op(high,event)
            self.assertEqual(actual,reference(high,event))
            self.assertLessEqual(max(ROW.unpack_from(actual,tag*72)),MAX)

    def test_random_and_invalid(self):
        rng = np.random.default_rng(20261229)
        for _ in range(2048):
            raw = rng.integers(0,MAX+1,size=(8,9),dtype="<u8").tobytes()
            event = FRAME.pack(int(rng.integers(8)),*rng.integers(0,LIMIT+1,size=9))
            self.assertEqual(self.op(raw,event),reference(raw,event))
        self.assertRaises(ValueError,self.op,EMPTY,FRAME.pack(8,*([0]*9)))
        self.assertRaises(ValueError,self.op,EMPTY,FRAME.pack(7,*([LIMIT+1]*9)))
        self.assertRaises(ValueError,self.op,EMPTY[:-1],bytes(80))
        self.assertRaises(ValueError,self.op,EMPTY,bytes(79))
        self.assertRaises(ValueError,self.op,EMPTY[:-8]+(MAX+1).to_bytes(8,"little"),bytes(80))
        self.assertEqual(self.op(EMPTY,bytes(80)),EMPTY)

    def test_order_and_subnormals(self):
        api = Selector(self.op)
        self.assertRaises(ValueError,api.select,0)
        api.start()
        self.assertRaises(ValueError,api.start)
        self.assertRaises(ValueError,api.select,8)
        self.assertRaises(ValueError,api.reveal,np.ones(9))
        saved = api.select(3)
        saved[:] = 10
        self.assertRaises(ValueError,api.select,2)
        for v in (0.,-1.,1.0001,math.inf,math.nan):
            self.assertRaises(ValueError,api.reveal,np.full(9,v))
            self.assertEqual(api.state,EMPTY)
        x = np.nextafter(0.,1.)
        self.assertAlmostEqual(api.reveal(np.full(9,x)),-math.log(x),places=11)
        self.assertEqual(api.position,1)
        self.assertRaises(ValueError,api.reveal,np.ones(9))

    def test_causal_interleaving(self):
        a,b = Selector(self.op),Selector(self.op)
        a.start()
        b.start()
        self.assertTrue(np.array_equal(a.select(0),b.select(0)))
        a.reveal(np.arange(1.,10.)/10)
        b.reveal(np.arange(9.,0.,-1)/10)
        self.assertTrue(np.array_equal(a.select(1),b.select(1)))
        a.reveal(np.full(9,.5))
        b.reveal(np.full(9,.5))
        self.assertFalse(np.array_equal(a.select(0),b.select(0)))
        self.assertEqual(a.state[72:],b.state[72:])

    def test_compact_two_arms_full_laws(self):
        self.assertEqual((compact.FADING,len(compact.ROLES),len(compact.EXPERTS)),(.97,8,9))
        rng = np.random.default_rng(71223)
        windows = rng.integers(0,256,(3,321),dtype=np.uint8)
        with patch.object(compact,"Local",Scripted):
            for reset in (True,False):
                api = Selector(self.op,reset)
                old = compact.RoleEditor(None)
                for idx,window in enumerate(windows):
                    if reset:
                        old = compact.RoleEditor(None)
                    old.start(bytes([idx])*64,int(window[0]))
                    api.start()
                    if idx:
                        self.assertEqual(api.state == EMPTY,reset)
                    for y in window[1:].tolist():
                        actual = old.distribution()
                        r,expert = old.local.current
                        pred = api.select(r)@expert
                        self.assertLess(float(abs(actual-pred).max()),1.e-12)
                        self.assertLess(abs(old.reveal(y)-api.reveal(expert[:,y])),1.e-11)
                        after = -np.frombuffer(api.state,"<u8").astype("d").reshape(8,9)/Q
                        self.assertLess(float(abs(after-old.coefficients).max()),1.e-10)
                    self.assertRaises(ValueError,api.select,0)


if __name__ == "__main__":
    unittest.main()
