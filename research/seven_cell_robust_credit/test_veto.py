"""Small complete enumerations independent of the analytic budget formulas."""
from fractions import Fraction as F
from itertools import combinations, combinations_with_replacement, product
import unittest

from veto_budget import controls, moments
from veto_sensitivity import count


class TestVeto(unittest.TestCase):
    def test_uniform(self):
        for n in range(9):
            for vals in combinations_with_replacement((-17,-1,15), n):
                for k in range(n+1):
                    sums = [sum(seq) for seq in combinations(vals,k)]
                    mu = F(sum(sums),len(sums))
                    var = sum((v-mu)**2 for v in sums)/len(sums)
                    self.assertEqual(moments(vals,k),(mu,var))

    def test_finite_budget(self):
        with self.assertRaises(ValueError):
            moments([],1)
        with self.assertRaises(ValueError):
            moments([2],-1)

    def test_exact_conditional(self):
        keys = [(1,0,0),(2,0,0),(2,1,0),(2,1,0),(2,1,1),(3,0,1),(3,1,0)]
        values = [15,-17,-1,15,-17,-1,15]
        groups = dict(uniform=[],vote=[0],vote_first=[0,1],vote_radius=[0,2],all=[0,1,2])
        for accepted in product((0,1),repeat=6):
            keep = [*accepted[:3],accepted[2],*accepted[3:]]
            rows = [(*g,b,s) for g,b,s in zip(keys,keep,values,strict=True)]
            ref = controls(rows)
            sets = list(combinations(range(len(keys)),sum(keep)))
            chosen = [i for i,b in enumerate(keep) if b]
            costs = [sum(keys[i][0] for i in ix) for ix in sets]
            def hist(ix, cols):
                return sorted(tuple(keys[i][c] for c in cols) for i in ix)
            for arm in ref:
                def valid(idx):
                    if arm=="uncertain":
                        return costs[idx]==min(costs)
                    return hist(sets[idx],groups[arm])==hist(chosen,groups[arm])
                scores = [sum(values[i] for i in ix) for j,ix in enumerate(sets) if valid(j)]
                mu = F(sum(scores),len(scores))
                self.assertEqual(ref[arm], (mu,sum((x-mu)**2 for x in scores)/len(scores)))

    def test_margin(self):
        for costs in combinations_with_replacement((0,1,3,5),5):
            for goal,strict in product(range(-1,28),(True,False)):
                changed = min((k for k in range(6) for js in combinations(costs,k)
                               if sum(js)>=goal+strict), default=None)
                self.assertEqual(changed,count(costs,goal,strict))

    def test_inconsistent_actions(self):
        with self.assertRaises(ValueError):
            controls([(2,0,0,1,15),(2,0,0,0,-1)])

    def test_empty_or_full(self):
        self.assertTrue(all(m==(0,0) for m in controls([]).values()))
        rows=[(4,0,1,1,15),(5,0,1,1,-17)]
        self.assertTrue(all(m==(-2,0) for m in controls(rows).values()))


if __name__ == "__main__":
    unittest.main()
