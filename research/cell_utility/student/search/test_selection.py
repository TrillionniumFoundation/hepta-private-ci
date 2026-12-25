from fractions import Fraction
from itertools import product,permutations
from unittest import TestCase
from .select import fractional
from .optimal import orbit,bound


class Bounds(TestCase):
    def test_exact_tie(self):
        for scores in ([1,1,1],[3,2,2],[2,2,0],[0,0,-3]):
            for gold in product((0,1),repeat=3):
                for k in range(1,4):
                    expected = 0.
                    for order in permutations(range(3)):
                        chosen = sorted(order,key=lambda j:-scores[j])[:k]
                        expected += (set(chosen)=={j for j in range(3) if gold[j]})/6
                    self.assertAlmostEqual(fractional(scores,gold,k),expected)

    def test_symmetric_labels(self):
        records = [([(1,),(1,)],bits,Fraction(1)) for bits in [(0,1),(1,0),(1,0),(0,0)]]
        r = bound(records)
        self.assertEqual(r['deterministic'],.25)
        self.assertEqual(r['randomized'],.375)
        self.assertEqual(r['within_randomized'],.625)
        self.assertEqual(r['conflicting'],1)
        self.assertEqual(orbit(*records[0][:2]),orbit(*records[1][:2]))

    def test_collision(self):
        records = [([(1,),(2,)],(0,1),Fraction(2)),
                   ([(2,),(1,)],(0,1),Fraction(1))]
        v = bound(records)
        self.assertEqual(v['within_deterministic'],1.)
        self.assertEqual(v['randomized'],2/3)
        self.assertEqual(v['deterministic'],2/3)
        self.assertEqual(v['classes'],1)

    def test_all_two_item_selectors(self):
        samples = [([(j,),(k,)],bits,Fraction(1+i)) for i,(j,k,bits) in
                   enumerate(product((1,2),(1,2),list(product((0,1),repeat=2))))]
        r = bound(samples)
        # A deterministic equivariant selector has one common bit on
        # identical pairs and one bit per identity on the mixed pair.
        best = 0
        for a,b,c,d in product((0,1),repeat=4):
            ans = {(1,1):(a,a),(1,2):(b,c),(2,1):(c,b),(2,2):(d,d)}
            u = sum(w for ((j,),(k,)),bits,w in samples if ans[j,k]==bits)
            best = max(best,u)
        self.assertEqual(r['deterministic'],float(best/sum(t[2] for t in samples)))
