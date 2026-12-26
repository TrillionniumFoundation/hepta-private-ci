from fractions import Fraction as F
from random import Random
from unittest import TestCase

from . import audit as k


class Audit(TestCase):
    def test_branches(self):
        rng = Random("small")
        for size in range(4):
            for rate in (0,256):
                world = k.o.law.panel.draw(rng,rate,size)
                for teacher in (0,28,56,117,126,131):
                    frames,bill = k.execute(world,teacher)
                    for mode,trace in zip(k.MODES,frames):
                        code = k.a.classify(trace,mode,True,mode==k.a.POST)
                        self.assertNotEqual(code,k.a.C if rate==0 else k.a.B)
                    self.assertEqual(frames[0].choice,frames[1].choice)
                    self.assertEqual(frames[1].success,bill[0])

    def test_conditional_failure(self):
        study = k.failures([(k.a.FACTORS[0],k.a.FACTORS[-1])]+[(F(1),F(1))]*(k.N-1))
        self.assertGreater(F(study["gate"]["expectation"]),1)
        self.assertGreater(F(study["replay"]["lower"]),F(1,2))
        self.assertEqual(study["feedback"]["marginal"],"1")
        self.assertGreater(F(study["feedback"]["conditional_yes"]),1)
