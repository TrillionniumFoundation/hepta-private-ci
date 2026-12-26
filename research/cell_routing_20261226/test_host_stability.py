from itertools import combinations,product
from random import Random
import unittest

from host_eval import links
from host_stability import withstand


def best(cost,bucket,cap,removed=()):
    x = [[0]*15 for _ in range(4)]
    for i,row in enumerate(cost):
        if i not in removed:
            x[bucket] = [a+b for a,b in zip(x[bucket],row,strict=True)]
    return links(x,cap)[bucket]


def brute(cost,bucket,cap,chosen):
    ids = range(len(cost))
    for n in range(1,len(cost)+1):
        for gone in combinations(ids,n):
            if best(cost,bucket,cap,gone)!=chosen:
                return n
    return None


class SmallDeletion(unittest.TestCase):
    def check(self,cost,i,cap):
        m = best(cost,i,cap)
        a = withstand(cost,m,i,cap)
        self.assertEqual(a["minimum"],brute(cost,i,cap,m))

    def test_binary_tables(self):
        for seq in product(range(2),repeat=9):
            rows = [[0]*15 for _ in range(3)]
            for q,z in enumerate(seq):
                rows[q//3][(0,2,4)[q%3]] = z
                rows[q//3][8] = 3
            self.check(rows,0,1)

    def test_empty_and_ties(self):
        for cap in range(4):
            for i in range(4):
                self.check([],i,cap)
                self.check([[2]*15]*6,i,cap)

    def test_unrestricted(self):
        rng = Random(52827)
        for _ in range(240):
            rows = [[rng.randrange(6) for _ in range(15)] for _ in range(rng.randrange(1,8))]
            self.check(rows,rng.randrange(4),rng.randrange(4))
