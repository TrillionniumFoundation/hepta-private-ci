import unittest

import numpy as np

from . import run as r
from . import peer as h


class Online(unittest.TestCase):
    def test_model(self):
        w=np.array(h.MODEL.unpack(r.s.model())[4:]).reshape(4,85)
        self.assertEqual(h.MODEL.size,1364)
        self.assertEqual(w.shape,(4,85))
        self.assertEqual(h.INPUT.size,604)
        self.assertEqual(h.FRAME.size,10)

    def test_denied(self):
        visible=(0,(2,1,2,3,4,5,6,1),(1,2,1,4))
        learners=[h.g.Gate(rate) for rate in h.g.RATES]
        actions,info=h.propose(learners,visible,0,False)
        self.assertIsNone(info)
        self.assertEqual(actions[:4],bytes([1]*4))
        h.finish(learners,info,255,[])
        self.assertFalse(any(sum(row) for gate in learners for row in gate.costs))
        with self.assertRaises(ValueError):
            h.finish(learners,info,0,[])

    def test_causal(self):
        visible=(0,(2,1,2,3,4,5,6,1),(1,2,1,4))
        learners=[h.g.Gate(rate) for rate in h.g.RATES]
        actions,info=h.propose(learners,visible,0,True)
        self.assertEqual(actions[:4],bytes([2]*4))
        self.assertEqual(info,(0,(5,5,5,5)))
        h.finish(learners,info,15,[((0,1,0),(1,3,1))]*2)
        self.assertGreater(learners[1].costs[0][0],0)
        self.assertFalse(any(sum(row) for j in (0,2,3) for row in learners[j].costs))

    def test_same_population(self):
        fake=[([1,2],[((j,1),2),((j,2),7)]) for j in range(4)]
        plan=r.s.schedules(bytes(32),fake,0)
        self.assertEqual(len(plan),3)
        for sets in zip(*plan,strict=True):
            self.assertEqual(len(sets),3)
            for panel in sets:
                self.assertEqual(len(panel),512)
                self.assertEqual(sorted((x,y) for x,y,_ in panel),sorted((x,y) for x,y,_ in sets[0]))
                self.assertEqual([z for _,_,z in panel],[z for _,_,z in sets[0]])
