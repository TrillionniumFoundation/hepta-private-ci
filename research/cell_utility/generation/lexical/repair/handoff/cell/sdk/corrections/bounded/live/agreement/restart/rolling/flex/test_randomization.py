from fractions import Fraction
from itertools import product
import unittest

from .randomization import pick_s
from prefix import Q


class Tiny(unittest.TestCase):
    def test_all_assignments(self):
        for counts in product(range(3),repeat=4):
            values = [profile for n,profile in zip(counts,[(0,0),(1,0),(0,1),(1,1)]) for _ in range(n)]
            wins = 0
            for sequence in product((0,1),repeat=len(values)):
                q = []
                for direction in (0,1):
                    applied = [1-v[z] for z,v in zip(sequence,values) if z==direction]
                    size = 2+len(applied)
                    q.append(((sum(applied)+1)*Q+size//2)//size)
                wins += int(q[0] <= q[1])
            self.assertEqual(pick_s(counts),Fraction(wins,2**len(values)))
