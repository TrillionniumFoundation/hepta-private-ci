from fractions import Fraction as Q
from unittest import TestCase
import zlib

from . import solve as s


class Bounds(TestCase):
    def test_bisection(self):
        def f(q):
            return q-3,q+2
        self.assertEqual(s.search(f,Q(245,2)),(120,126))
        self.assertEqual(s.search(lambda q:(q,q),1),(1,2))

    def test_pack(self):
        raw=[1,0,1,0,1,0,0,0,1,1,1]
        self.assertEqual(zlib.decompress(bytes.fromhex(s.pack(raw))),bytes([21,7]))

    def test_intervals(self):
        for duration in (True,False):
            lo,hi=s.interval(s.S//3,2140,duration)
            self.assertTrue(lo<Q(1,3)<hi)
