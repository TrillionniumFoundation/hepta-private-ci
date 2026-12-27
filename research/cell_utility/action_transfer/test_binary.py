import numpy as np
from unittest import TestCase
from random import Random
from fractions import Fraction as F
from .test_envelope import brute,score
from .binary import lift,reverse


class Dyadic(TestCase):
    def test_lift(self):
        x = np.array([[1.e-20,1.],[-1.,np.pi]])
        y = np.array([[[.1,.4]]])
        a,b,d = lift(x,y)
        for u,v in ((x,a),(y,b)):
            for row,r in zip(u.reshape(-1,2),v.reshape(-1,2),strict=True):
                self.assertEqual(r[0],0)
                self.assertEqual(F(r[1],d),F(float(row[1]))-F(float(row[0])))

    def test_reverse(self):
        rand = Random(928)
        for _ in range(32):
            pair = lambda:(rand.randint(-2,2),rand.randint(-2,2))
            es = [[(rand.randrange(3),[(0,0),pair(),pair()]) for j in range(rand.randint(1,3))]
                  for i in range(4)]
            r = reverse(es)
            vals = []
            for key in ("both","threshold","scale"):
                c,x,t = r[key]
                self.assertEqual(c,sum(score(e,x,t) for e in es))
                vals.append(c)
            self.assertEqual(vals+[r["individual"]],brute(es))
