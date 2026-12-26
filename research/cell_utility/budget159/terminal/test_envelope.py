from fractions import Fraction as F
from itertools import product
import random
import unittest

from .envelope import LABELS,values,action,optimize,histogram,score


class Envelope(unittest.TestCase):
    def test_terminal(self):
        for c,p,t in product(range(5),range(21),range(-4,13)):
            args = (F(c,2),F(p,20),F(t,4))
            v = values(*args)
            self.assertEqual(action(*args),LABELS[v.index(max(v))])

    def test_finite(self):
        rng = random.Random(315)
        for n in range(1,6):
            for _ in range(15):
                rows = [(F(1,n),F(rng.randrange(11),5),F(rng.randrange(8),7)) for j in range(n)]
                calls = F(7,3)
                t,v,_ = optimize(rows,calls)
                truth = max(score(histogram(rows,labels),calls) for labels in product(LABELS,repeat=n))
                self.assertEqual(truth,v)
                self.assertEqual(score(histogram(rows,[action(c,p,t) for _,c,p in rows]),calls),v)
                brute = max((sum(m*max(values(c,p,s)) for m,c,p in rows)-s/4-calls/100,-s)
                            for s in {x+j for m,x,p in rows for j in [-1,0,1]})
                self.assertEqual(brute,(v,-t))

    def test_missed_gain(self):
        rows = [(F(1),F(0),F(3,5))]
        self.assertEqual(action(F(0),F(3,5),F(1)),5)
        self.assertEqual(score(histogram(rows,[5]),1),F(-3,50))
        self.assertEqual(optimize(rows,1),(0,F(-1,100),3))

    def test_edge_and_errors(self):
        for x in (0,2):
            for p in (0,F(1,2),1):
                r = [(F(1),F(x),p)]
                self.assertEqual(optimize(r,7)[1],max(score(histogram(r,[k]),7) for k in LABELS))
        for z in [[],[(0,1,1)],[(1,3,1)],[(1,0,0.5)],[(1,1,2)]]:
            with self.assertRaises(ValueError):
                optimize(z,1)
