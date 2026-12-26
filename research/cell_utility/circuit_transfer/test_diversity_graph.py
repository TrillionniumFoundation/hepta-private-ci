from itertools import permutations,product
import unittest
from fractions import Fraction as F
import json
from pathlib import Path
import os
import diversity_graph as g


class Graph(unittest.TestCase):
    def test_repeated(self):
        for n in range(2,7):
            degrees = set()
            for phi in product(range(n), repeat=n):
                if any(i==j for i,j in enumerate(phi)):
                    continue
                multiset = tuple(sorted(phi))
                if multiset in degrees:
                    continue
                degrees.add(multiset)
                all0 = {p for p in permutations(phi) if all(i!=j for i,j in enumerate(p))}
                m,k = g.probabilities(phi)
                self.assertEqual(len(all0),k)
                self.assertEqual(m,[[F(sum(row[i]==j for row in all0),k) for j in range(n)]
                                     for i in range(n)])

    def test_preference(self):
        x = g.choose([0b1110,0b1110,0b0011],[1,2,3])
        self.assertEqual(x["learned"],[2,2,0])
        self.assertEqual(x["global_top"],[1,0,0])

    def test_no_self(self):
        for phi in ([0],[0,1],[1,-1],[1,2],[True,0]):
            with self.assertRaises(ValueError):
                g.probabilities(phi)

    def test_diversity(self):
        self.assertEqual(g.avoid(0,()),1)
        self.assertEqual(g.avoid(6,(1,)*6),265)

    @unittest.skipUnless(os.getenv("MATRIX"),"public archived metrics required")
    def test_public(self):
        scope,p = g.inspect(os.environ["MATRIX"])
        self.assertEqual(scope,json.loads((g.HERE/"diversity_scope.json").read_bytes()))
        self.assertEqual(len(list(g.splits(p))),55)
        for key,_,a,train,b,test in g.splits(p):
            self.assertEqual(len(a.clients),len(b.clients))
            self.assertFalse({a.tasks[j].rsplit("-",1)[0] for j in train}&
                             {b.tasks[j].rsplit("-",1)[0] for j in test})
