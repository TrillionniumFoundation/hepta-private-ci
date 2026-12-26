from itertools import product, combinations
from math import comb
import unittest

from quorum import early, decide, subset_winners, tolerance


def count(votes):
    return [votes.count(k) for k in range(3)]


def winner(votes):
    a = count(votes)
    return a.index(max(a))


class TestVote(unittest.TestCase):
    def test_all_small_cases(self):
        for n in range(1, 7):
            for v in product(range(3), repeat=n):
                c = count(v)
                w = winner(v)
                good = -1
                for removed in range(n):
                    ways = count([winner(x) for x in combinations(v, n-removed)])
                    self.assertEqual(ways, subset_winners(c, n-removed))
                    if sum(ways) == ways[w]:
                        good = removed
                    for rule in range(3):
                        self.assertEqual(decide(c, rule, removed),
                                         w if good == removed else rule)
                self.assertEqual(tolerance(c,w), good)

    def test_possible_suffixes(self):
        for n in range(1, 6):
            for rule, k in product(range(3), range(n)):
                outcomes = {}
                for votes in product(range(3), repeat=n):
                    label = decide(count(votes), rule, k)
                    for p in range(n+1):
                        outcomes.setdefault(votes[:p], set()).add(label)
                for votes in product(range(3), repeat=n):
                    t = min(i for i in range(n+1) if len(outcomes[votes[:i]]) == 1)
                    self.assertEqual(early(votes, 3, rule, k), (next(iter(outcomes[votes])), t))

    def test_larger_cases(self):
        n = comb(30,18)
        self.assertEqual(subset_winners([30,0],18), [n,0])
        self.assertEqual(subset_winners([0,0,0,0,30],18), [0,0,0,0,n])
        self.assertEqual(sum(subset_winners([6]*5,18)), n)
        with self.assertRaises(ValueError):
            subset_winners([6,5],18)


if __name__ == "__main__":
    unittest.main()
