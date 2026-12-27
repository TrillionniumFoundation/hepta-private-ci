from fractions import Fraction as F
from itertools import permutations
import unittest

from . import ledger as l


class Reports(unittest.TestCase):
    def test_exact(self):
        for pattern in range(128):
            v = (0,)+tuple(pattern>>j&1 for j in range(7))
            for i in range(3):
                x = l.levels(v,i)
                debit = l.debit(x)
                self.assertEqual(l.no_growth(x),debit==0)
                for c in range(1,33):
                    by_position = l.position(v,c,i)
                    self.assertEqual(by_position[i],l.total(x,c))
                    self.assertEqual(sum(by_position),v[-1])
                    self.assertLessEqual(l.increase(x,c),(c-1)*debit)
                    self.assertEqual(l.increase(x,c),l.total(x,c)-l.total(x,1))
                    if c<=3:
                        rows = [l.order(v,w) for w in permutations([0,1,2]+[i]*(c-1))]
                        self.assertEqual(by_position,tuple(F(sum(col),len(rows))
                            for col in zip(*rows,strict=True)))

    def test_collision(self):
        book = l.Entries()
        self.assertTrue(book.post(1,b"a"))
        self.assertFalse(book.post(1,b"a"))
        with self.assertRaises(ValueError):
            book.post(1,b"b")
        self.assertTrue(book.post(2,b"a"))
        self.assertEqual(book.rows,{1:b"a",2:b"a"})

    def test_coalesce(self):
        v = tuple(map(F,(0,3,-5,4,1,1,7,-2)))
        records = {0:b"old",1:b"same",2:b"same"}
        baseline = l.consolidated([0,1,2],records,v)
        for order in permutations([0,1,2]):
            for i in range(3):
                for c in range(1,33):
                    self.assertEqual(l.consolidated([i]*c+list(order),records,v),baseline)
