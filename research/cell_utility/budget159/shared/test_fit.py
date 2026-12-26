from unittest import TestCase
import numpy as np
from .fit import safe,pack,unpack,direct


class SharedRows(TestCase):
    def test_wire(self):
        x = np.random.default_rng(527).normal(size=(8,49))
        y = np.arange(24).reshape(8,3)
        a,b = x.T@x,x.T@y
        raw = pack(a,b)
        self.assertEqual(len(raw),10976)
        c,d = unpack(raw)
        np.testing.assert_array_equal(a,c)
        np.testing.assert_array_equal(b,d)
        for short in (raw[:-1],b"",raw+b"!",b"\xff"*len(raw)):
            with self.assertRaises(ValueError):
                unpack(short)

    def test_prefix(self):
        a,b = (4,()),(5,())
        x = (2,(a,a,a))
        y = (1,(x,b,b))
        self.assertTrue(safe(y,y))
        self.assertTrue(safe(y,(1,(a,b,b))))
        self.assertFalse(safe(y,a))
        self.assertFalse(safe(y,(1,(b,b,b))))
        self.assertFalse(safe(y,(2,(x,b,b))))
        self.assertFalse(safe(a,x))

    def test_pooled(self):
        rng = np.random.default_rng(23)
        x,y = rng.normal(size=(14,49)),rng.normal(size=(14,3))
        rows = [(z.T@z/7,z.T@w/7) for z,w in zip(np.split(x,2),np.split(y,2))]
        got = direct(rows,100)
        full = direct([(x.T@x/14,x.T@y/14)],100)
        np.testing.assert_allclose(got,full,atol=1.e-10)
        np.testing.assert_allclose(got,direct(rows*2,100),atol=1.e-10)
