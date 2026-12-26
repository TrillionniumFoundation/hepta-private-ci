from itertools import combinations_with_replacement
from unittest import TestCase
from . import price as p


class Settlement(TestCase):
    def test_faces(self):
        points=[p.Q(x,4) for x in range(5)]
        for low,left,high,right in combinations_with_replacement(points,4):
            for any_,part in (((left,right),(low,high)),((high,right),(low,left))):
                for a,b in [(-5,1),(1,-5),(3,1),(-1,-2),(0,0)]:
                    self.assertEqual(p.gain(any_,part,a,b),p.g.robust(a,b,any_,part))

    def test_off(self):
        z=p.Q(2563,2560)
        self.assertEqual(p.probability(1290,p.g.OFF,(1,1),(z,z)),(0,0))

    def test_direction(self):
        for n in (16,1024,1290,4096):
            r=p.Q(2563,2560)
            u=p.Q(997,1000)
            h=p.integer(n,u,r)
            self.assertTrue(1024*u**n<=r**h<1024*u**n*r)
