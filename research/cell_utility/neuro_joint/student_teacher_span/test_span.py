"""Rational consistency and order invariance on simulated small matrices."""
from itertools import permutations
from random import Random
import unittest

from . import basis as b
from . import rank as r


class TestSpan(unittest.TestCase):
    def test_canonical(self):
        vectors=[(1,2,-3,2),(0,2,1,4),(1,4,-2,6),(3,0,-1,3)]
        all_keys=set()
        for order in permutations(vectors):
            data=b.Basis(order)
            self.assertEqual(len(data.rows),3)
            self.assertEqual(len(data.null(4)),1)
            all_keys.add(data.key())
        self.assertEqual(len(all_keys),1)

    def test_random(self):
        rng=Random(908)
        for n in range(1,10):
            for width in range(1,12):
                rows=[tuple(rng.randint(-3,3) for _ in range(width)) for j in range(n)]
                basis=b.Basis(rows)
                kernel=basis.null(width)
                self.assertEqual(len(basis.rows)+len(b.Basis(kernel).rows),width)
                for row in rows:
                    self.assertFalse(any(b.project(row,kernel)))
                self.assertEqual(b.Basis(kernel).key(),b.Basis(basis.null(width)).key())
                test=tuple(rng.randint(-3,3) for _ in range(width))
                self.assertEqual(any(b.project(test,kernel)),basis.add(test))
                self.assertEqual(basis.key(),b.Basis([test,*reversed(rows)]).key())

    def test_scale(self):
        limit=b.m.LIMIT
        self.assertEqual(r.bound((0,limit),(2,-1)),limit//2)
        self.assertEqual(r.bound((0,limit),(2,1)),0)
        self.assertEqual(r.winner([10,10,3]),0)
        self.assertEqual(b.contrasts([(1,0),(0,1)]),((-1,1),))

    def test_raw_head(self):
        zero=(0,)*85
        lock={"models":{"empty":{"model":r.root(zero)}}}
        self.assertEqual(r.raw_weights({},"empty",lock),zero)
