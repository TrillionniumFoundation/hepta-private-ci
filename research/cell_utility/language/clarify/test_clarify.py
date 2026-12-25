from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import unittest
import numpy as np

from .study import chance,select,sensitivity


class MissingAnswer(unittest.TestCase):
    def test_every_small_population(self):
        for n in range(8):
            for r in range(n+1):
                for b in range(n+1):
                    totals = [sum(i<r for i in group) for group in combinations(range(n),b)]
                    for a in range(-1,n+1):
                        self.assertEqual(chance(n,r,b,a),
                            Fraction(sum(t<=a for t in totals),len(totals)))

    def test_rank_excludes_nonqueries(self):
        p = np.array([3,3,1,3,3])
        q = np.array([1,2,1,0,3])
        gaps = {1:np.array([4,1,25,6,7]),2:np.array([3,7,33,8,9])}
        ranks = select(list("abcde"),p,q,gaps,{"1":{"cut":3},"2":{"cut":5}})
        self.assertEqual(ranks["precision"],[1,0])
        self.assertEqual(set(ranks["blind"]),{0,1})

    def test_outputs(self):
        d = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertFalse(d["passed"])
        for name,v in d["arms"].items():
            for series in v["reports"].values():
                for row in series.values():
                    self.assertEqual(v["autonomous"]+row["assisted_ceiling"],row["total_ceiling"])
                    for pct,s in row["sensitivity"].items():
                        m = int(pct)*row["prompts"]//100
                        self.assertEqual(m,s["failures"])
                        self.assertEqual(s["worst_writes"],max(v["autonomous"],row["total_ceiling"]-m))
                        self.assertEqual(s["uniform_pass"],float(Fraction(int(s["numerator"]),int(s["denominator"]))))
        self.assertEqual(d["simulator"]["arms"]["pilot"]["granted"],73)
        with self.assertRaises(ValueError):
            sensitivity(1,2,1,1,0,0)
