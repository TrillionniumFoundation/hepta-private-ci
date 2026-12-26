from fractions import Fraction as Q
from unittest import TestCase

from . import source as s

d=s.d


class Projection(TestCase):
    def test_integer(self):
        self.assertEqual((len(d.SHAPES),d.DEN.bit_length(),d.MAX_FRAME),(84,474,7496))
        fixture=bytes((0,66,83,66))
        rows=d.expand(fixture)
        self.assertEqual(rows,[d.SHAPES[0]]*66+[d.SHAPES[-1]]*66)
        for v in (fixture[1:],fixture+b"!",bytes([1,0,1,132]),bytes([84,132]),
                  bytes([2,66,2,66]),bytes([4,131]),bytes([3,133])):
            self.assertRaises(ArithmeticError,d.expand,v)
        for z in (0,2,95):
            old=s.b.histogram([d.weights(row,z) for row in rows],d.UNIT,d.ROUNDS)
            self.assertEqual(d.counts(rows,z),old)
            ready,_=s.a.a.quantize(old,d.DEN)
            self.assertEqual(d.four(old),(ready[1],sum(ready[2:6]),sum(ready[6:])))
        bad=[d.DEN-1]+[0]*32
        self.assertRaises(ArithmeticError,d.four,bad)

    def test_mixture(self):
        exact=d.mixed(list(range(96)),96)
        coarse=d.mixed(list(range(96)),99)
        self.assertEqual(s.b.peer_law(list(range(96)),96)[1],exact)
        for model in (exact,coarse):
            for row in model:
                self.assertEqual(sum(Q(v,sum(row)) for v in row),1)
        expected=s.b.restore(s.l.correct.ratios(exact,coarse))
        self.assertEqual(d.correction(exact,coarse),s.a.encode(expected))

    def test_decline(self):
        header=d.KINDS[0]+d.VERSION
        for v in (header,header+bytes(7488),header+b"\xff"*7488,
                  b"!"*8,d.KINDS[2]+d.VERSION,d.KINDS[1]+d.VERSION+b"\x01"):
            self.assertRaises(ArithmeticError,d.open_model,v)
        for v in ((0,0,0,0),(-1,2,2,3),(6,1,0,0)):
            self.assertRaises(ArithmeticError,d.weights,v,1)
        self.assertRaises(ArithmeticError,d.mixed,[1]*96,1)
        self.assertRaises(ArithmeticError,d.correction,[[0]*48]*96,[[1]*48]*96)
