from collections import defaultdict
from itertools import product
from unittest import TestCase

from . import intervals as i


def brute(weights,threshold,n):
    known = defaultdict(set)
    for size in range(n+1):
        for seq in product(range(5),repeat=size):
            total = first = 0
            for j,k in enumerate(seq,1):
                total += weights[k]
                if total>threshold and not first:
                    first = j
            known[tuple(seq.count(k) for k in range(5))].add(first)
    return known


class Passage(TestCase):
    def test_all_permutations(self):
        cap = 7
        for w,goal in (((9,8,7,5,-4),15),((5,4,3,2,-16),8),((5,5,5,5,-5),10)):
            known = brute(w,goal,cap)
            for h,times in known.items():
                seen = {f for f in range(cap+1) if i.feasible(h,w,goal,f)}
                self.assertEqual(seen,times)
            n = sum(map(len,known.values()))
            lower = [i.count_lower(w,goal,cap,z)["at_least"] for z in (4,2,1)]
            self.assertEqual(n,lower[-1])
            self.assertEqual(lower,sorted(lower))

    def test_boxes(self):
        for groups in range(8):
            rows = i.boxes(groups,4)
            expected = {h for h in product(range(0,4*groups+1,4),repeat=4) if sum(h)==4*groups}
            self.assertEqual(set(map(tuple,rows)),expected)
            self.assertEqual(len(rows),len(expected))

    def test_inclusion(self):
        for slack in range(10):
            for width in range(1,5):
                expected = sum(max(0,1+slack-sum(h)) for h in product(range(width),repeat=4))
                self.assertEqual(i.box_points(slack,width),expected)
