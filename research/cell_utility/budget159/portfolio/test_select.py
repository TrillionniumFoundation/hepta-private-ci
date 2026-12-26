from fractions import Fraction as F
from itertools import combinations,product
from unittest import TestCase
from ..causal.tree import cut
from ..shared.fit import safe
from .select import select,expectation,value,send,receive


class Selection(TestCase):
    def test_proof(self):
        for pair in product(product((F(0),F(1),F(2)),repeat=3),repeat=2):
            menus = list(combinations(range(3),2))
            scores = [value(pair,k) for k in menus]
            ids,top,proof = select(pair,2,2)
            self.assertEqual(expectation(pair,2),sum(scores)/len(scores))
            self.assertEqual(select(pair,2,1)[:2],(ids,top))
            self.assertLessEqual(max(scores),proof["upper"])
            self.assertGreaterEqual(value(pair,ids),F(3,4)*max(scores))

    def test_complement(self):
        rows = [[F(x) for x in r] for r in ((3,3,0),(0,0,2))]
        ids,top,proof = select(rows,2,2)
        self.assertEqual(ids,[0,2])
        self.assertEqual(top,[0,1])
        self.assertGreater(value(rows,ids),value(rows,top))
        self.assertGreater(proof["bytes"],0)

    def test_encoding(self):
        for q in (F(0),F(1),F(123,65537),F(2**512,3**4096)):
            s = send(q)
            self.assertEqual(receive(s),q)
            with self.assertRaises(ValueError):
                receive(s+b"x")

    def test_cut_invariance(self):
        terminal = [(a,()) for a in (0,4,5)]
        arms = terminal+[(1,(t,)) for t in terminal]
        for children in product(arms,repeat=3):
            old = 2,children
            small = cut(old)
            self.assertTrue(safe(old,small))
            for row in product(*[(a,cut(a)) for a in children]):
                new = 2,row
                self.assertTrue(safe(old,new))
                self.assertEqual(cut(new),small)
