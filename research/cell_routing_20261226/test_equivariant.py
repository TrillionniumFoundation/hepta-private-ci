from fractions import Fraction as F
from itertools import combinations, permutations, product
from math import prod
import unittest

from allocate import feasible
from equivariant import allocate, lower, same


def brute(counts, bins, plan, h):
    present = [(k,a) for k in set(bins) for a in range(4) for _ in range(counts[k][a])]
    worst = F(10**9)
    for d in range(h+1):
        for removals in combinations(present,d):
            data = [row.copy() for row in counts]
            for k,a in removals:
                data[k][a] -= 1
            score = prod(F(sum(data[k][:v+1])+v+1, sum(data[k][:2])+2)
                         for k,v in zip(bins,plan,strict=True))
            worst = min(worst,score)
    return worst


class TestOmission(unittest.TestCase):
    def test_all_labels(self):
        for bits in product(range(2),repeat=8):
            rows = [list(bits[:4]),list(bits[4:])]
            for bins, policy in [((0,1),(0,2)), ((0,1,0,1),(2,0,2,0))]:
                for h in range(3):
                    self.assertEqual(lower(rows,bins,policy,h), brute(rows,bins,policy,h))

    def test_permutation(self):
        a = [[8,0,0,0],[0,0,9,1],[1,4,6,9]]
        x = (1,0,1,2,0)
        ref = allocate(a,x)
        for p in permutations(range(5)):
            moved = allocate(a,[x[j] for j in p])
            for k,(b,t,m) in ref.items():
                self.assertEqual(moved[k], (tuple(b[j] for j in p),t,m))

    def test_tie_fallback(self):
        rows = [[5,0,0,0],[0,0,8,0]]
        t = allocate(rows,[0,0,1])
        self.assertEqual(t["unique"][:2], ((1,1,1),True))
        self.assertTrue(all(assignment == (1,1,1) for assignment,_,_ in t.values()))
        self.assertFalse(same([0,0,1], (0,1,2)))
        self.assertEqual([b for b in feasible(3) if same([0,0,1],b)], [(1,1,1)])


if __name__ == "__main__":
    unittest.main()
