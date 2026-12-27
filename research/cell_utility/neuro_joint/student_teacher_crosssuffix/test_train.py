from types import SimpleNamespace
import unittest
from . import train as t


class Features(unittest.TestCase):
    def test_slices(self):
        a = bytes((0,3,1,32))
        b = bytes((1,0,5,2,33,32))
        c = bytes((2,1,32))
        obs = SimpleNamespace(roles=a+b+c,history=37)
        row = t.identifiers(obs)
        self.assertEqual(row,(37,(37,1,c),(37,1,b+c),(37,0,a+b+c),(37,0,a+b+c),a+b+c))

    def test_slot(self):
        for b in ((0,1),(2,0),(5,2,32,32),(2,1,32,0)):
            with self.assertRaises(ArithmeticError):
                t.identifiers(SimpleNamespace(roles=bytes(b),history=0))

    def test_dedup(self):
        a = ("airline","q",42,True)
        b = ("airline","q",69,False)
        c = ("retail","q",11,True)
        self.assertEqual(t.features([a,a,b]),{"q":(1,1,0,1,0)})
        self.assertEqual(t.features([a,b,c]),{"q":(1,1,1,1,1)})
