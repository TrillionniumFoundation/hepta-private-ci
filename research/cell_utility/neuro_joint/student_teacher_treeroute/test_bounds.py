from fractions import Fraction as F
from itertools import permutations,product
from unittest import TestCase

from . import bounds as b


class TestBounds(TestCase):
    def test_moments(self):
        for m in range(2,8):
            weights={j:j*j%7 for j in range(m)}
            outcomes=[b.cost(weights,order) for order in permutations(weights)]
            mean=F(sum(outcomes),len(outcomes))
            variance=sum((x-mean)**2 for x in outcomes)/len(outcomes)
            answer=b.random_order(weights)
            self.assertEqual(F(answer["mean"]),mean)
            self.assertEqual(F(answer["variance"]),variance)
            self.assertEqual(b.cost(weights,b.by_weight(weights)),min(outcomes))

    def test_transport(self):
        for values in ((1,2,2),(7,1,-1),(0,0,0),(9,-1,-4)):
            for radius in (F(0),F(1,6),F(1,3),F(1,2),F(2,3),F(1)):
                possible=[]
                for freq in product(range(7),repeat=3):
                    tv=F(sum(abs(i-2) for i in freq),12)
                    if sum(freq)==6 and tv<=radius:
                        possible.append(F(sum(x*y for x,y in zip(freq,values)),6))
                self.assertEqual(b.worst(values,radius)[0],min(possible))

    def test_thresholds(self):
        self.assertEqual(b.threshold((1,-1),0)["status"],"nonpositive_at_start")
        self.assertEqual(b.threshold((4,8),4)["status"],"positive_throughout")
        self.assertEqual(b.threshold((0,8),4)["radius"],"1/4")
        self.assertEqual(b.threshold((0,8),0)["radius"],"1/2")
        self.assertEqual(b.threshold((0,0,3,3),1)["radius"],"5/12")
