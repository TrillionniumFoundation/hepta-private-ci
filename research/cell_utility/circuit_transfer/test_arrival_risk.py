from fractions import Fraction as F
from itertools import combinations,product
from math import comb
from pathlib import Path
import json
import unittest

import arrival_risk as a
import arrival_cutoff as c

HERE = Path(__file__).resolve().parent


class Risk(unittest.TestCase):
    def test_all_six_coordinates(self):
        rows = [(1,-1,0,1,1,-1),(-1,1,0,0,0,0),(0,1,1,-1,0,1)]
        hist = [[rows[0],2],[rows[1],3],[rows[2],1],[(0,)*6,4]]
        source = [rows[0]]*2+[rows[1]]*3+[rows[2]]
        high = [2,1,1,2,1,1]
        z = c.panel_counts(hist,high)
        ok = [0]*7
        for bits in product(range(2),repeat=6):
            delta = [sum(x[j]*t for x,t in zip(source,bits)) for j in range(6)]
            if all(0<=a<=b for a,b in zip(delta,high)):
                ok[sum(bits)] += 1
        self.assertEqual(z["success"],ok)
        self.assertEqual(z["failure"],[comb(6,i)-y for i,y in enumerate(ok)])
        for p in (F(0),F(1,4),F(1,3),F(1)):
            exact = a.probability(hist,range(6),high,p)
            self.assertEqual(c.window([z],p),(exact,exact))
            cut = c.panel_counts(hist,high,2)
            lo,hi = c.window([cut],p)
            self.assertLessEqual(lo,exact)
            self.assertLessEqual(exact,hi)
            for pair in combinations(range(6),2):
                self.assertGreaterEqual(a.probability(hist,pair,high,p),exact)

    def test_symmetric(self):
        for n in (1,3,10):
            for p in (F(0),F(1,4),F(1,2)):
                hist = [[[-1],n],[[1],n]]
                self.assertEqual(a.symmetric_loss(n,p),1-a.probability(hist,[0],[n],p))
            lo,hi = a.bracket(n)
            self.assertEqual(hi-lo,F(1,10**8))

    def test_counts(self):
        data = json.loads((HERE/"arrival_hist.json").read_bytes())
        self.assertEqual(a.calculate(data),json.loads((HERE/"arrival_risk.json").read_bytes()))
        report = c.solve(data)
        self.assertEqual(report,json.loads((HERE/"arrival_cutoff.json").read_bytes()))
        lo,hi = (F(report[k]) for k in ("minimum_guarantee","maximum_excluded"))
        self.assertEqual(hi-lo,F(1,10**12))
        self.assertGreaterEqual(c.window(report["counts"],lo)[0],F(19,20))
        self.assertLess(c.window(report["counts"],hi)[1],F(19,20))

    def test_reject_changed_histogram(self):
        data = json.loads((HERE/"arrival_hist.json").read_bytes())
        data[0]["changes"][0][1] += 1
        with self.assertRaises(ValueError):
            a.calculate(data)


if __name__=="__main__":
    unittest.main()
