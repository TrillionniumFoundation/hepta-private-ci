from fractions import Fraction as F
from types import SimpleNamespace
import unittest

import numpy as np

if __package__:
    from .routes import Weights, partition, infer, locate, combine, area, diagonal, choose, sweep, routing
else:
    from routes import Weights, partition, infer, locate, combine, area, diagonal, choose, sweep, routing


class Tests(unittest.TestCase):
    def test_full_denominator(self):
        groups = np.array([0,1,1,1]*4)
        p = SimpleNamespace(teacher=np.repeat(np.arange(4),4),group=groups,
                            y=np.zeros(16,np.int64))
        weights = Weights(p.teacher,groups)
        a = np.tile([0,1,-1],(16,1))
        b = np.tile([0,-1,1],(16,1))
        mask = np.arange(16)%4==1
        h,_ = partition(a,b,mask,p,weights)
        self.assertEqual(diagonal(h,weights),sweep(a,b,p.y,p.teacher,groups)[0])
        # A single hit in the three-row task is 1/6 of a teacher's macro average.
        self.assertEqual(locate(h[0],F(1,2)).macro,(weights.scale//6,)*4)
        self.assertTrue(area(h)["any"])
        self.assertEqual(area(h)["area"], "0")
        self.assertEqual(choose(h,weights)["stable"][0],(F(1,2),F(1,2)))

    def test_all_pairs(self):
        rng = np.random.default_rng(783242)
        for n in (12,24,48):
            p = SimpleNamespace(teacher=np.repeat(np.arange(4),n//4),
                                group=np.arange(n)%3,y=rng.integers(0,4,n))
            a,b = rng.integers(-4,5,(2,n,4))
            w = Weights(p.teacher,p.group)
            for mask in (routing(a,np.arange(n),"old"), np.zeros(n,bool),
                         routing(a,np.arange(n),"early")):
                h,_ = partition(a,b,mask,p,w)
                for x in h[0]:
                    for y in h[1]:
                        got = infer(a,b,mask,(x.mid,y.mid))
                        d = (got==p.y).astype(int)-(a.argmax(1)==p.y).astype(int)
                        for k in range(4):
                            values = []
                            for g in range(3):
                                s = d[(p.teacher==k)&(p.group==g)]
                                values.append(F(int(s.sum()),len(s)))
                            self.assertEqual(F(combine(x,y)[k],w.scale),sum(values)/3)
                            self.assertEqual(F(w.deleted(x,y)[k],w.scale),(sum(values)-max(values))/2)

    def test_bad_data(self):
        with self.assertRaises(ValueError):
            Weights(np.array([0,0]),np.array([1,1]))
