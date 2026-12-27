from collections import Counter
from itertools import combinations,permutations,product
from math import comb
from unittest import TestCase
from .exposure import classes,is_left,weights


class Exposure(TestCase):
    def test_class_and_count(self):
        lengths=[(40,40,40),(24,24,24),(12,14,11),(17,13,15),(33,34,28)]
        # Both one-block and two-block short prefixes are possible.
        for mode in ("short","long","count"):
            pairs=[]
            for perm in permutations(range(5)):
                if perm[0]>perm[-1]:
                    continue
                row=[lengths[i] for i in perm]
                pairs.append((is_left(row,mode),is_left(row[::-1],mode)))
            actual=Counter(map(sum,pairs))
            self.assertEqual(classes(lengths,mode),tuple(actual[j] for j in range(3)))
            pairs=pairs[1:]  # First pair is the two old orders.
            counts=Counter(map(sum,pairs))
            for m in (1,2,3):
                total,vector=weights(tuple(counts[i] for i in range(3)),m)
                self.assertEqual(total,comb(len(pairs),m)*2**m)
                expected=Counter(sum(values) for subset in combinations(pairs,m)
                                 for values in product(*subset))
                self.assertEqual(vector,[expected[j] for j in range(m+1)])

    def test_extremes(self):
        self.assertEqual(weights((0,8,0),8)[1],[comb(8,i) for i in range(9)])
        self.assertEqual(weights((2,0,2),4)[1],[0,0,16,0,0])
        self.assertEqual(weights((0,0,1),1)[1],[0,2])
        self.assertRaises(ArithmeticError,classes,[(1,1,1)]*4,"count")
