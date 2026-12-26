from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations_with_replacement
from random import Random
from unittest import TestCase

from . import refine as a

l = a.l


class Accuracy(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = a.library()
        cls.fn,_ = cls.library.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.library.__exit__(None,None,None)

    def test_expand(self):
        source = Random(901)
        values = [0,1,2,3,4,5,17,1<<53,1<<118]
        rows = l.boundary().tolist()
        for sequence in combinations_with_replacement(values,5):
            result = max(sum(x*y for x,y in zip(sequence,row,strict=True)) for row in rows)
            self.assertEqual(result,a.expanded(sequence))
        for _ in range(2000):
            sequence = [source.randrange(1<<119) for _ in range(5)]
            result = max(sum(x*y for x,y in zip(sequence,row,strict=True)) for row in rows)
            self.assertEqual(result,a.expanded(sequence))

    def test_envelope(self):
        for rate in l.x.RATES:
            increments = l.steps(rate).tolist()
            rows = l.boundary().tolist()
            cutoff = a.np.array([0,0,220,39,183,402,788],dtype=a.np.int32)
            @lru_cache(None)
            def exact(n,dist):
                if n==0:
                    return Q(0)
                future = [1 if dist-w<=cutoff[n] else exact(n-1,dist-w) for w in increments]
                return max(sum(Q(weight,l.DEN)*v for weight,v in zip(row,future,strict=True)) for row in rows)
            for bits in (54,118):
                array = a.integrate(self.fn,bits,rate,cutoff,4)
                for n,buf in zip((4,6),array,strict=True):
                    table = a.unpack(buf,bits)
                    for j in (0,82,403,797,1090,2781,5309):
                        value = exact(n,j)*(1<<bits)
                        self.assertTrue(table[j]-n<=value<=table[j])

    def test_prices(self):
        self.assertEqual(a.prices([10,10,8,5,4,0],[9,8,3,0]),[2,2,5,5])
        self.assertRaises(ArithmeticError,a.prices,[10,7,5],[3])
        self.assertRaises(ArithmeticError,a.prices,[10,7,5],[10])

    def test_codec(self):
        rng = Random(33)
        for span in [0,1,5,12,17,31,32]:
            for n in [1,2,7,35,1082]:
                values = [5380+rng.randrange(1<<span) for _ in range(n)]
                buf = a.compact(values)
                self.assertEqual(a.restore(buf,n),values)
                self.assertRaises(ArithmeticError,a.restore,buf[:-1],n)
        self.assertRaises(ArithmeticError,a.restore,b"\x00"*4+b"\x01\xff",3)
