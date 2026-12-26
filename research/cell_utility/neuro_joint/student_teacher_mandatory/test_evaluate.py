from fractions import Fraction as F
from unittest import TestCase

from . import evaluate as e


class Anytime(TestCase):
    def test_sequence(self):
        x = e.x
        task = x.a.Frame(1,((x.a.s.z.READ,(0,1,0,0,0,0)),),1,1)
        # A hand-written test bound exercises a sequence of real projections, without scoring panels.
        result = e.f.Result((1,0,0,0,89),F(0),F(0),F(0),F(0),F(0))
        engine = e.Evidence(x.POST,result)
        for k in range(90):
            self.assertRaises(ArithmeticError,engine.fixed)
            engine.observe(k+1,task,True,True)
        self.assertEqual(engine.first,75)
        self.assertEqual(engine.fixed(),(True,False))
        self.assertEqual(engine.value,x.a.FACTORS[x.a.B]**90)

    def test_unsupported(self):
        x = e.x
        engine = e.Evidence(x.PRE,e.f.solve(4,x.PRE))
        task = x.a.Frame(1,(),0,None)
        self.assertRaises(ArithmeticError,engine.observe,1,task,True,False)
        self.assertFalse(engine.ready)
        self.assertRaises(ArithmeticError,engine.fixed)
