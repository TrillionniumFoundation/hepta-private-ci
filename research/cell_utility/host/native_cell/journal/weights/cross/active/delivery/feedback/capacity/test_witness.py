"""Independent witnesses. No public archive read or encoded answer used for selecting a rule."""
import unittest
from itertools import product

from prefix import ACTIONS
from .audit import ARMS, check, group_count, hand, length, project
from .policy import policy
from .proof import bare, compact


class Witness(unittest.TestCase):
    def test_groups(self):
        for n in range(1, 10):
            for block in product((0, 1), repeat=n):
                allowed = [i for i in range(1, n) if block[i] and block[i-1]]
                ranks = [0]*(1+n//2)
                for bits in product((0, 1), repeat=len(allowed)):
                    active = {k for k, v in zip(allowed, bits) if v}
                    ranks[sum(k-1 not in active for k in active)] += 1
                self.assertEqual(ranks, [group_count(block, p) for p in range(len(ranks))])
        self.assertEqual(group_count((1,)*17, 1), 135)
        self.assertEqual(group_count((1,)*18, 1), 150)

    def test_lengths(self):
        domains = ("airline", "retail")
        for domain in domains:
            m = len(ACTIONS[domain])-1
            for n in (1, 4, 16):
                for suffix in ((0,), (0, 0), (2, m+1, 3, 0)):
                    xs = (1,)+(m+2,)*(n-1)+suffix
                    c, f = length(xs[:-1], m)
                    self.assertEqual(c, len(compact(xs, m))+2)
                    self.assertEqual(f, len(bare(xs, m))+2*(3+m))
                    for k in ("A", "B"):
                        actual, _ = policy(domain, k).request(xs)
                        self.assertEqual(hand(xs[:-1], domain, k == "B"), len(actual)-6)

    def test_denied_prefix(self):
        from .audit import STAGES
        data = {key: [(1, 15, 2, 0, 0, 1)]*4 for key in STAGES}
        costs = project("airline", 14, data, 8)
        for k in ARMS:
            self.assertEqual(len(costs[k]), 8)
            self.assertEqual([i for i, x in enumerate(costs[k]) if x[1]], [4])
            self.assertEqual([i for i, x in enumerate(costs[k]) if x[2] == 0],
                             {"H": list(range(8)), "S": list(range(4)), "X": [0, 3, 6]}.get(k, []))
            with self.assertRaises(ValueError):
                check("C4096", k, dict(wire={"I": [2, 80, 10]}, fixed=0), costs[k])
