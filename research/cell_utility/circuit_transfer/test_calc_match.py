from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import unittest
import calc_match as c


class Match(unittest.TestCase):
    def test_grid(self):
        for n in range(65):
            for size in range(n+1):
                out = c.thin(list(range(n)),size)
                self.assertEqual(len(set(out)),size)
                self.assertEqual(out,sorted(out))
        self.assertEqual(c.thin(range(12),4),[1,4,7,10])
        self.assertEqual(c.thin(range(10),10),list(range(10)))

    def test_raw(self):
        pool = [[1,None,None,2],[None,1,2,3],[1,2,3,4]]
        raw,controlled,common = c.libraries(pool)
        self.assertEqual(raw[4],[0,1,2])
        self.assertEqual(raw[0],[0,2])
        self.assertEqual(set(map(len,controlled)),{2})
        self.assertEqual(common,[[2]]*8)

    def test_exact_uniform(self):
        for pool in ([[1,None,None,1],[None,None,None,1],[None,1,1,None]],
                     [[None]*4,[1]*4,[1]*4],[[None]*4 for _ in range(3)]):
            order = [1,0,2]
            mass,empty = c.law(order,pool)
            exact = c.Counter()
            for state in product(range(4),repeat=3):
                picked = next(((j,state[j]) for j in order if pool[j][state[j]]),None)
                exact[picked] += F(1,64)
            computed = c.Counter({(j,k):v for j,k,v in mass})
            computed[None] = empty
            self.assertEqual(computed,exact)

    def test_tie(self):
        rows = [[(1,1,0,1)]*24 for _ in range(c.N)]
        for j in range(4):
            rows[j][j] = (1,1,1,1)
        rows[0][4] = rows[4][4] = (1,1,1,1)
        r = c.layer(rows)["requested"]
        self.assertEqual(r["best_fixed"],[0,1,2,3])
        self.assertFalse(r["passed"])


if __name__=="__main__":
    unittest.main()
