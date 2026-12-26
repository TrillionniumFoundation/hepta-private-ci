from itertools import combinations, product
from math import comb
from random import Random
import unittest

from .codec import pack, instructions, restore, unbag, bag, width


class Ranks(unittest.TestCase):
    def test_colex(self):
        for n in range(11):
            for m in range(n+1):
                ranks = set()
                for subset in combinations(range(n), m):
                    ranks.add(bag(subset))
                    self.assertEqual(unbag(bag(subset), n, m), subset)
                self.assertEqual(ranks, set(range(comb(n, m))))

    def check(self, labels, guesses):
        for raw in (True, False):
            packet, costs = pack(labels, guesses, raw)
            self.assertLessEqual(costs["bits"], 1+width(7**len(labels)))
            self.assertEqual(costs["bits"]+costs["pad"], len(packet)*8)
            actual = [restore(op, p) for op, p in zip(instructions(packet, len(labels)), guesses, strict=True)]
            self.assertEqual(list(labels), actual)

    def test_all_small(self):
        for n in range(3):
            for labels in product(range(7), repeat=n):
                for guesses in product(range(7), repeat=n):
                    self.check(labels, guesses)
        for p in range(7):
            for y in range(7):
                self.check([p]*15+[y]+[p]*15, [p]*31)

    def test_varied(self):
        rng = Random(734219)
        for n in (4, 7, 8, 12, 33, 96, 255, 4096):
            for every in (1, 2, 3, 7, 22, 647):
                p = [rng.randrange(7) for _ in range(n)]
                y = [(x+1+rng.randrange(6)) % 7 if i % every == 0 else x for i, x in enumerate(p)]
                self.check(y, p)
