import unittest
from fractions import Fraction as F
from itertools import product
from .envelope import reachable,admitted,observed


class Envelopes(unittest.TestCase):
    def test_exact_grid(self):
        # Exhaust all binary start calendars for three requests and three teachers.
        # Witness coordinates before centering have at most eighth-tick denominators
        # before applying a common shift. Eighth ticks include every witness.
        for vector in product((0,1),repeat=9):
            starts = {k:vector[3*k:3*k+3] for k in range(3)}
            for count in (1,2):
                sets,_ = reachable(starts,count)
                minimum = {}
                for i,j in product(range(-12,13),repeat=2):
                    d = (0,i,j)
                    key = tuple(sorted(k for _,k in sorted(
                        (min(8*v[l]+d[l] for l in range(3)),k)
                        for k,v in starts.items())[:count]))
                    span = max(d)-min(d)
                    minimum[key] = min(minimum.get(key,999),span)
                self.assertEqual(set(sets),set(minimum))
                for key,(width,strict,offsets,*_) in sets.items():
                    self.assertEqual(observed(starts,offsets,count),key)
                    self.assertLessEqual(width*8,minimum[key])
                    self.assertLessEqual(minimum[key],width*8+4)
                    self.assertEqual(strict,minimum[key]!=width*8)
                    self.assertEqual(key in admitted(sets,F(width,2)),not strict)

    def test_open_boundary(self):
        starts = {0:(0,3,3),1:(3,0,3),2:(3,3,3)}
        sets,_ = reachable(starts,1)
        self.assertEqual(sets[1,][:2],(0,True))
        self.assertEqual(admitted(sets,0),[(0,)])
        self.assertIn((1,),admitted(sets,F(1,1000000)))

    def test_strictly_positive(self):
        starts = {0:(0,4,4),1:(4,1,4),2:(4,4,4)}
        sets,_ = reachable(starts,1)
        self.assertEqual(sets[1,][:2],(1,True))
        self.assertEqual(admitted(sets,F(1,2)),[(0,)])
        self.assertIn((1,),admitted(sets,F(501,1000)))


if __name__=="__main__":
    unittest.main()
