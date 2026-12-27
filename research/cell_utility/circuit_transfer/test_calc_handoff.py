from fractions import Fraction as F
from pathlib import Path
import json
import os
import unittest
import calc_handoff as h


class Handoff(unittest.TestCase):
    def test_no_feedback(self):
        f = h.p.features("buy 2 plus 4")
        x = h.s.unit(0,0,f,(("+",("x",0),("x",1)),))
        actual = h.State(0,"shared",F(1,2),False)
        actual.offered = [[0,1,"6"]]
        actual.feedback(0,lambda *_:self.fail("teacher read"))
        actual.seen.add(0)
        with self.assertRaises(ValueError):
            actual.verify_reads(1)
        shadow = h.State(0,"shared",F(1,2),True)
        shadow.offered = [[-1,1,"6"]]
        shadow.feedback(0,lambda j,k:x)
        shadow.verify_reads(1)

    def test_through_censor(self):
        feat = h.p.features("buy 2 plus 4")
        program = (("+",("x",0),("x",1)),)
        data = [feat]*16
        ranks = h.rankings(data,h.s.Cell(-1))
        seen = []
        def oracle(j,k):
            self.assertIn(j//2,seen)
            return h.s.unit(j,j%4,feat,program)
        states = h.forecast(data,ranks,oracle,lambda b,t:seen.append(b))
        for w in states:
            if w.arm in ("combined","shared") and not w.shadow:
                self.assertEqual(w.seen,{0,1})
                self.assertEqual(w.offered[2:],[ [0,1,"6"] ]*14)

    def test_limit_and_tie(self):
        feat = h.p.features("buy 2 plus 4")
        program = (("+",("x",0),("x",1)),)
        world = h.State(0,"combined",F(1,2),False)
        hx = h.s.unit(-1,-1,feat,program)
        world.learned[0] = h.s.unit(0,0,feat,program)
        self.assertEqual(world.select(7,((F(1,2),hx),[(F(1,2),0)])),hx)
        self.assertEqual(world.select(7,(None,[(F(1,2),0)])),world.learned[0])
        self.assertIsNone(world.select(7,(None,[(F(3,7),0)])))

    def test_loss(self):
        w = h.State(0,"shared",F(0),False)
        w.offered = [[None,0,None],[0,1,"2"],[0,1,"0"],[0,1,"0"]]
        self.assertEqual(h.score(w,["2"]*4,[[False]*4,[False]*4,[True]*4,[True,False,False,False]]),
                         [3,1,1,1,2,3,0,[0,1,-1,0]])


if __name__=="__main__":
    unittest.main()
