from fractions import Fraction as F
from unittest import TestCase

from . import identify as i,optimal as o


class Partitions(TestCase):
    def test_feedback_relation(self):
        equal = {1:{7},2:{7},4:{7}}
        split = {1:{7},2:{8},4:{8}}
        many = {1:{7},2:{8},4:{9}}
        mixed = {1:{7,8},2:{8}}
        self.assertEqual(i.terminal(equal,0,"binary"),{0:7})
        self.assertEqual(i.terminal(split,1,"binary"),{1:7,0:8})
        self.assertIsNone(i.terminal(split,2,"binary"))
        self.assertIsNone(i.terminal(many,1,"binary"))
        self.assertEqual(i.terminal(many,1,"label"),{1:7,2:8,4:9})
        for mode in i.MODES:
            self.assertIsNone(i.terminal(mixed,1,mode))

    def test_canonical_states(self):
        for world in i.t.s.stream(i.t.DEV,"original",0,4):
            states = tuple(i.history(world))
            self.assertEqual(len(set(states)),30)
            for s in states:
                for action in s.available(3,"both"):
                    self.assertIn(s.advance(action,i.z.observe(world,s.j,action)),states)

    def test_practice(self):
        worlds = list(dict.fromkeys(i.t.s.stream(i.t.DEV,"original",0,8)))
        rows = {x:F(i.p.TOTAL,len(worlds)) for x in worlds}
        proof = i.build(rows)
        scores = []
        for mode in i.MODES:
            value,policy = o.solve(proof,mode)
            self.assertEqual(o.evaluate(rows,proof,mode,policy),value)
            self.assertEqual(o.verify(proof,mode,policy)[0],value.value(i.c.FEE))
            scores.append(value.value(i.c.FEE))
        self.assertLessEqual(scores[0],scores[1])
