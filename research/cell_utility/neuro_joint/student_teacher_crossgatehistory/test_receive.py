import unittest
from itertools import product
from . import receive as r


class Gates(unittest.TestCase):
    def test_flags(self):
        for pos,abroad in product(product(range(2),repeat=3),repeat=2):
            value = r.code(pos,abroad)
            self.assertEqual(bool(value&1),any(a and not b for a,b in zip(pos,abroad)))
            self.assertEqual(bool(value&2),sum(pos)>=2)

    def test_bits(self):
        for size in range(25):
            row = [(i*3)%4 for i in range(size)]
            raw = r.pack(row)
            self.assertEqual(r.unpack(raw,size),row)
        with self.assertRaises(ArithmeticError):
            r.unpack(b"\xff",1)

    def test_decision(self):
        self.assertEqual(r.stage(False,[0,0,1],3),0)
        self.assertEqual(r.stage(True,None,0),1)
        self.assertEqual(r.stage(True,[1,0,1],3),2)
        self.assertEqual(r.stage(True,[0,0,1],2),3)
        self.assertEqual(r.stage(True,[0,0,1],1),4)
        self.assertEqual(r.stage(True,[0,0,2],3),5)
