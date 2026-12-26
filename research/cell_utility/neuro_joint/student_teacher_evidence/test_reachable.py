from itertools import combinations_with_replacement
from math import comb
from unittest import TestCase

from . import reachable as r


class Coverage(TestCase):
    def test_pair_order(self):
        for k in (0,3,16,48):
            i,j = r.triangle(k)
            self.assertEqual(len(i),comb(k+2,2))
            self.assertTrue(all(0<=x+y<=k for x,y in zip(i,j,strict=True)))

    def test_small_exhaustive(self):
        # Shift the threshold only for a toy count comparison so crossings exist by step 9.
        from dataclasses import replace
        for bits in (8,16):
            layer = replace(r.s.create(bits),threshold=(1<<bits)//3)
            limit = 10
            for codes in r.SYMBOLS.values():
                hit = possible = 0
                for size in range(1,limit+1):
                    for path in combinations_with_replacement(codes,size):
                        score = sum(layer.down[k] for k in path)
                        hit += score<=layer.threshold<score+size
                        possible += score<=layer.threshold<=score+size
                self.assertEqual(r.enumerate_two(layer,codes,limit),(hit,possible))

    def test_full_length_slice(self):
        for mode,codes in r.SYMBOLS.items():
            for bits in (16,24,40):
                layer = r.s.create(bits)
                results,witness = r.narrow(layer,codes,100)
                self.assertEqual(r.enumerate_two(layer,codes,100),(results["fallback"],results["potential"]))

    def test_no_early_success(self):
        outcome = r.run(r.SYMBOLS,32)
        for mode in r.SYMBOLS:
            for row in outcome["counts"][mode].values():
                self.assertEqual(row["fallback"],0)
                self.assertEqual(sum(row["errors"].values()),0)
