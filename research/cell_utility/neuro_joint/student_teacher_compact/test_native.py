from random import Random
from unittest import TestCase

from . import native as n

c = n.c


class Native(TestCase):
    def test_source(self):
        for model in c.models():
            self.assertNotIn(b"$",n.hia_input(model))
        self.assertNotIn(b"$",n.rust_input())

    def test_restore(self):
        with n.rust() as (k,artifact):
            self.assertGreater(artifact["size"],0)
            rng = Random(427)
            for model in c.models():
                t = model.id
                for _ in range(1000):
                    rank = rng.randrange(c.HIST)
                    h = c.unrank(rank)
                    first = rng.choice([0,rng.randrange(75,513)])
                    okay = c.i.feasible(h,model.weights,model.layer.threshold,first)
                    packed = (rank*model.slots+model.time(first))*2+t
                    self.assertEqual(k.verify(t,packed),packed if okay else n.ERROR)
                    self.assertEqual(k.verify(1-t,packed),n.ERROR)

    def test_bounds(self):
        with n.rust() as (k,_):
            self.assertEqual(k.verify(2,0),n.ERROR)
            self.assertEqual(k.advance(2,0,1,0),n.ERROR)
            for t in range(2):
                self.assertEqual(k.verify(t,t),t)
                self.assertEqual(k.verify(t,n.MASK),n.ERROR)
                self.assertEqual(k.verify(t,t+2),n.ERROR)
                self.assertEqual(k.advance(t,t,0,0),n.ERROR)
                self.assertEqual(k.advance(t,t,2,0),n.ERROR)
                self.assertEqual(k.advance(t,t,1,5),n.ERROR)
                self.assertEqual(k.advance(t,t,1,1 if t else 4),n.ERROR)
                end = t
                for ordinal in range(1,513):
                    out = k.advance(t,end,ordinal,0)
                    self.assertEqual(out>>48,int(ordinal>=75))
                    end = out&n.MASK
                self.assertEqual(k.verify(t,end),end)
                self.assertEqual(k.advance(t,end,513,0),n.ERROR)
