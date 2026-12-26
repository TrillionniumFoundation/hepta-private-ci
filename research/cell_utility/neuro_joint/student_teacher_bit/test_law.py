from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from . import law as a


class Model(TestCase):
    def test_path(self):
        rows = [[2,0,1,0,2],[1,1,2,1,0],[0,1,0,1,3],[0,0,0,0,5]]
        for length in (1,2,3,5):
            observed = a.histogram(rows,5,length)
            exact = [0]*(length+1)
            for first in range(len(rows)):
                for labels in product(range(5),repeat=length):
                    prob = 1
                    current = first
                    for value in labels:
                        prob *= rows[current][value]
                        current = (current+1+a.x.ALPHABET[value])%len(rows)
                    exact[labels.count(4)] += prob
            self.assertEqual(observed,exact)

    def test_uniform(self):
        den,table = a.peer_law([2]*96,3)
        expected = [Q(v,3**47) for v in a.binomial(47,2,3)]
        self.assertTrue(all([Q(v,den) for v in row]==expected for row in table))
        self.assertTrue((a.restore(a.encode(table))==1).all())

    def test_roles(self):
        den,table = a.peer_law([0]*8+[1]*88,1)
        independent = a.binomial(47,2,3)
        for idx in (0,7,8,31,32,95):
            result = [Q(v,3**48) for v in independent]
            result[47 if idx>=8 else 0] += Q(1,3)
            result[31 if idx>=8 else 32] += Q(1,3)
            self.assertEqual(result,[Q(v,den) for v in table[idx]])

    def test_loss(self):
        hist = [[1]]*96
        law = [[1,0] if z<32 else [0,1] for z in range(96)]
        lo,hi = a.risk(hist,1,law,1)
        expectation = Q(0)
        for group in (range(32),range(32,96)):
            pred = Q(sum(z*a.BASE[z] for z in group),256*sum(a.BASE[z] for z in group))
            expectation += sum((Q(z,256)-pred)**2*a.BASE[z] for z in group)/576
        self.assertLessEqual(lo,expectation)
        self.assertLessEqual(expectation,hi)
