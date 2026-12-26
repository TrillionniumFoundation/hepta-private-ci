from fractions import Fraction as F
from itertools import combinations,product
from math import comb
from unittest import TestCase
from ..direct_flight_uniform.solve import size
from .run import payoff
from .automaton import compile_bank,compare,expand,refine,separate
from .wire import (ordinal,subset,options,rank_row,unrank_row,dimensions,layers,encode_bank,decode_bank)


class Codec(TestCase):
    def test_colex(self):
        for n in range(9):
            for k in range(n+1):
                ranks = set()
                for ids in combinations(range(n),k):
                    index = ordinal(n,ids)
                    ranks.add(index)
                    self.assertEqual(subset(n,k,index),ids)
                self.assertEqual(ranks,set(range(comb(n,k))))

    def test_layer(self):
        for mode in (False,True):
            for n in range(1,7):
                for z in (range(1,n) if n>1 else (0,)):
                    rows = [(a,*r) for a in range(2)
                            for r in product(range(n),repeat=1+a+mode)
                            if max(r)>=z and (z or a)]
                    self.assertEqual(options(z,n,mode),len(rows))
                    for j,row in enumerate(rows):
                        self.assertEqual(rank_row(row,z,n,mode),j)
                        self.assertEqual(unrank_row(j,z,n,mode),row)
        for height in range(2,8):
            for states in range(height+1,16):
                for v in range(dimensions(states,height,8,True)):
                    sizes = layers(states,height,v)
                    self.assertTrue(sum(sizes)==states-1 and len(sizes)==height)
                    self.assertTrue(min(sizes)==sizes[0]==1)

    def test_all_trees(self):
        for paid in (False,True):
            for p in range(3):
                n = 1<<size(p,paid)
                for codes in product(range(n),repeat=2):
                    model = compile_bank(p,paid,codes)
                    wire = encode_bank(paid,*model)
                    rows,roots,echo = decode_bank(wire,paid,2)
                    self.assertEqual(echo,b"\x02")
                    self.assertEqual(refine(p,paid,codes)[1][-1],len(rows))
                    self.assertEqual(sum(separate(rows,paid).values()),comb(len(rows),2))
                    compare(p,paid,codes,rows,roots)
                    compare(p,paid,expand(p,paid,rows,roots),*model)

    def test_larger(self):
        for paid in (False,True):
            codes = (0,13,57,1<<11,(1<<size(6,paid))-1)
            model = compile_bank(6,paid,codes)
            compact = encode_bank(paid,*model)
            rows,roots,_ = decode_bank(compact,paid,len(codes))
            compare(6,paid,codes,rows,roots)
            self.assertEqual(sum(separate(rows,paid).values()),comb(len(rows),2))
            self.assertEqual(len(rows),refine(6,paid,codes)[1][-1])

    def test_errors(self):
        # One live state has a single possible body bit for a sole root.
        raw = encode_bank(False,*compile_bank(1,False,[1]))
        self.assertEqual(raw,b"\x01\x01\x02\0\x01")
        for bad in (b"",raw[:-1],raw+b"\0",raw[:-1]+b"\x80",raw[:-1]+b"\0"):
            with self.assertRaises(ValueError):
                decode_bank(bad,False,1)
        with self.assertRaises(ValueError):
            decode_bank(raw,True,1)
        with self.assertRaises(ValueError):
            decode_bank(raw,False,2)

    def test_payoff(self):
        for cold in range(-9,10):
            for change in range(-6,7):
                slope = F(change,3)
                span = payoff(cold,slope)
                for t in range(1,32):
                    label = bool(span and t>=span[0] and (span[1] is None or t<=span[1]))
                    self.assertEqual(label,t*slope>cold)
