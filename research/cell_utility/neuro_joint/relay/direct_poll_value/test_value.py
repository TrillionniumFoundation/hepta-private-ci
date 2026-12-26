from fractions import Fraction as F
from itertools import product
from random import Random
import unittest
from .price import panel,profit


class Examples(unittest.TestCase):
    def test_joint(self):
        out = panel([(0,(1,1,2,0)),(2,(1,2,1,1)),(4,(0,1,1,0))])
        self.assertEqual(out["hull"][0][:2],(0,F(1,3)))
        self.assertEqual(out["probes"]["joint"]["greatest"],-F(1,2))
        self.assertEqual(out["probes"]["round_half"]["lengths"],[2,0,2])
        self.assertTrue(out["impossible_uniform"])

    def test_price_savings(self):
        out = panel([(1,(0,5,2,-1)),(2,(-1,1,2,-5))])
        self.assertEqual(out["hull"],[])
        self.assertFalse(out["impossible_uniform"])
        self.assertTrue(all(profit(v,(0,0,1))>0 for v in out["bad"]))

    def test_random(self):
        rng = Random(20261225)
        for _ in range(40):
            values = [(F(rng.randrange(-10,20),10),rng.randrange(1,11),
                       rng.randrange(1,11),F(rng.randrange(-3,5),3)) for j in range(12)]
            out = panel(list(enumerate(values)))
            for x,y,z in product((F(0),F(1,10),F(2,3)),repeat=3):
                def gain(v):
                    return profit(v,(x,y,z))
                actual = max(map(gain,values))
                self.assertEqual(actual,max(map(gain,out["good"])))
                self.assertEqual(min(map(gain,values)),min(map(gain,out["bad"])))
                if z==0:
                    predicted = any(l<=y<=r and x<a+m*y for l,r,a,m in out["hull"])
                    self.assertEqual(predicted,actual>0)


if __name__=="__main__":
    unittest.main()
