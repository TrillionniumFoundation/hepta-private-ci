from collections import Counter
from fractions import Fraction as Q
from itertools import combinations
from unittest import TestCase

from . import laws as a


class Neighborhoods(TestCase):
    def test_small(self):
        for k in range(8):
            total,rows = a.project([[int(j==i) for j in range(8)] for i in range(8)],1,k,7)
            for i,row in enumerate(rows):
                counts = Counter(sum(j<i for j in selected) for selected in combinations(range(7),k))
                self.assertEqual([counts[j] for j in range(k+1)],row)
                self.assertEqual(sum(row),total)

    def test_composition(self):
        src = [list(range(48)),list(reversed(range(48)))]
        n = sum(src[0])
        for big in a.DEGREES:
            higher,rows = a.project(src,n,big)
            for small in a.DEGREES:
                if small>big:
                    continue
                low,direct = a.project(src,n,small)
                base,thin = a.project(rows,higher,small,big)
                for x,y in zip(direct,thin,strict=True):
                    self.assertEqual([Q(v,low) for v in x],[Q(v,base) for v in y])

    def test_reject(self):
        self.assertRaises(ArithmeticError,a.project,[[1]*48],48,48)
        self.assertRaises(ArithmeticError,a.project,[[1]*48],47,1)
