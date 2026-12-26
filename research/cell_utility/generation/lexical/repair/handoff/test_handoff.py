"""Synthetic tight example, failed labels, and independent small enumeration."""
from itertools import combinations
import unittest
import numpy as np

from .. import fit
from .learn import initial,learn,coverage,decision,separate


class Handoff(unittest.TestCase):
    def test_tight_example(self):
        live = initial()
        self.assertEqual(coverage(live),0)
        x = np.vstack([np.zeros(8,bool),np.eye(8,dtype=bool)])
        for i,row in enumerate(x):
            label = fit.hand(row)
            self.assertEqual(decision(live,row),-1)
            np.testing.assert_array_equal(live,learn(live,row,label,False))
            live = learn(live,row,label,True)
            self.assertEqual(coverage(live),2**i)
        for i in range(256):
            row = np.array([bool(i & (1<<j)) for j in range(8)])
            self.assertEqual(decision(live,row),fit.hand(row))

    def test_misspecification(self):
        live = initial()
        for i in range(4):
            row = np.array([bool(i&1),bool(i&2)]+[False]*6)
            label = int(row[0]^row[1])
            live = learn(live,row,label,True)
        self.assertFalse(live[0].any())
        self.assertEqual(coverage(live),0)

    def test_bitset_count(self):
        for seed in range(3):
            x = np.random.default_rng(seed).integers(0,2,size=(11,8)).astype(bool)
            d = fit.dictionary(x)
            cases = [p for p in combinations(range(11),5)
                     if np.unique(d[list(p)].T,axis=0).shape[0]==18]
            n,chosen = separate(x)
            self.assertEqual(n,len(cases))
            self.assertEqual(chosen,cases[0] if cases else None)
