from itertools import combinations_with_replacement
from unittest import TestCase

from . import precision as p


class Bracket(TestCase):
    def test_reconstruct(self):
        for codes in p.r.SYMBOLS.values():
            for bits in (8,16,24):
                layer = p.s.create(bits)
                counts = p.coarse(layer,codes,100)
                self.assertEqual(len(counts),p.r.enumerate_two(layer,codes,100)[0])
                self.assertTrue(p.select(layer,codes,counts).all())
                self.assertTrue((counts.sum(axis=1)<=100).all())

    def test_nested(self):
        for bits in range(1,54):
            a,b = p.s.create(bits),p.s.create(bits+1)
            for k,l in zip((*a.down,a.threshold),(*b.down,b.threshold),strict=True):
                self.assertIn(l,(2*k,2*k+1))

    def test_score_match(self):
        n = 9
        for codes in p.r.SYMBOLS.values():
            for layer in (p.s.create(8),p.s.create(24)):
                groups = {}
                expected = set()
                for size in range(n+1):
                    for seq in combinations_with_replacement(codes,size):
                        key = (size,sum(layer.bias[k] for k in seq))
                        hist = tuple(seq.count(k) for k in codes)
                        for prev in groups.setdefault(key,[]):
                            z = tuple(a-b for a,b in zip(prev,hist,strict=True))
                            expected.add(max(z,tuple(-t for t in z)))
                        groups[key].append(hist)
                self.assertEqual(p.support(layer,codes,n)["nonzero_differences_up_to_sign"],len(expected))
