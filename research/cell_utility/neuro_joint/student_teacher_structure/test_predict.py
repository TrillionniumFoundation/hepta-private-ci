from random import Random
from unittest import TestCase

from . import predict as p

np,k = p.np,p.k


class Model(TestCase):
    def test_exact(self):
        raw = [[1,1,1]]*6
        self.assertEqual(p.exact(raw,(0,1,2)),90)
        self.assertEqual(p.exact(raw,(0,1,2),(4,1)),30)

    def test_branches(self):
        rng = Random(42)
        events = bytes(rng.choices(p.x.ALPHABET,(20,3,4,3,2),k=p.m.P*p.m.N))
        prior = p.p.simulate(events,list(range(48)))
        with k.library() as (fn,compiler):
            data,cost = p.policies(fn,p.m.r.project(events),prior,True)
        self.assertEqual(set(data["variants"]),set(p.MODELS))
        self.assertTrue(data["exact"])
        for key in ("combined","fast"):
            self.assertLessEqual(abs(sum(data[key])-k.SCALE),1)
        for row in data["variants"].values():
            self.assertTrue(all(0<=v<=95*k.SCALE//256 for v in row["prediction"]))
            self.assertEqual(len(row["half"]["first"]),48)

    def test_rank(self):
        h = [p.p.prior.relative((0,0,0,0,32)),p.p.prior.relative((32,0,0,0,0))]
        values = k.array(h)
        self.assertEqual(values[0,0],0)
        self.assertGreater(values[0,1],0)
        self.assertEqual(values[1,0],1)
        self.assertLess(values[1,-1],1)
