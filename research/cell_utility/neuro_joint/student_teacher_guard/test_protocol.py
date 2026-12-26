from fractions import Fraction as F
from unittest import TestCase

from . import protocol as p


class Protocol(TestCase):
    def test_critical(self):
        for t in (F(9,8),F(3,2)):
            for count in (1,8,17):
                for groups in (1,3):
                    m = (1+t)/2
                    k = p.critical(t,m,count,groups)
                    self.assertLessEqual(groups*m**count,p.ALPHA*t**k)
                    self.assertGreater(groups*m**count,p.ALPHA*t**(k-1))

    def test_order(self):
        row = [500]*126
        front = [row.copy() for i in range(48)]
        front[19][0] -= 1
        front[38][0] -= 1
        blocks = p.assign(front,"sorted")
        self.assertEqual(blocks[0][:4],(19,38,0,1))
        self.assertEqual(sorted(sum(blocks,())),list(range(48)))
        self.assertEqual(p.assign(front,"local")[1],(1,))

    def test_limits(self):
        for width in (1,16):
            bounds = p.limits(width)
            self.assertLess(bounds["guard"],bounds["drift"])
            for boundary in ("guard","drift"):
                vector = [1000]*126
                vector[0] += bounds[boundary]-1
                self.assertEqual(p.choose(vector,width)[boundary],p.BASE)
                vector[0] += 1
                self.assertEqual(p.choose(vector,width)[boundary],p.ALT)
            self.assertEqual(p.choose([38]*126,width)["pair"],0)

    def test_moment_vertices(self):
        for radius in (0,p.RADIUS):
            q = F(47,55)+radius
            theta = radius*F(55,24)
            self.assertEqual(q/3-(1-q)*F(47,24),theta)
            t = p.CUE_BASE
            for a in (F(1,2),F(1,4),F(1,8)):
                for b in (F(1,2),F(1,4),F(1,8)):
                    h = a*b
                    r = (theta+F(47,6)*h)/(F(1,3)+F(47,6)*h)
                    color = 1-(1-1/t)*(a/4+h/6)
                    self.assertLessEqual(r*(2*t**3+3*t+1)/6+(1-r)*color,p.moment(radius))
