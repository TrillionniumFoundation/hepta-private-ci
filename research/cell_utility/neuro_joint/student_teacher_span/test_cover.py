"""Exhaustive small subspace covers, including an example where a maximum-rank choice loses."""
from itertools import combinations
from random import Random
import unittest

from . import cover as c


class TestCover(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(c.cover({},0)["upper"],0)

    def test_non_greedy(self):
        def axes(indices):
            return tuple(tuple(int(i==j) for j in range(6)) for i in indices)
        example={0:axes([0,1,2,3]),1:axes([0,1,4]),2:axes([2,3,5])}
        result=c.cover(example,6)
        self.assertEqual((result["lower"],result["upper"],result["greedy"]),(2,2,3))

    def test_random(self):
        rng=Random(718)
        for width in range(1,8):
            for _ in range(20):
                groups={}
                for j in range(6):
                    key=c.b.Basis(tuple(rng.randint(-1,1) for _ in range(width))
                                  for i in range(rng.randrange(1,4))).key()
                    if key:
                        groups[j]=key
                rank=len(c.b.Basis(v for g in groups.values() for v in g).rows)
                if rank<width:
                    continue
                result=c.cover(groups,rank)
                exact=next(k for k in range(1,len(groups)+1)
                           if any(len(c.b.Basis(v for j in subset for v in groups[j]).rows)==rank
                                  for subset in combinations(groups,k)))
                self.assertEqual((result["lower"],result["upper"]),(exact,exact))
