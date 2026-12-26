from fractions import Fraction as F
from unittest import TestCase

from . import online as a


class Online(TestCase):
    def test_information(self):
        x = (0,0,1,0,0,0)
        y = (0,1,0,0,0,0)
        moves = tuple((a.s.z.READ,v) for v in (x,x,y))
        pre = a.Frame(1,moves,4,None)
        post = a.Frame(1,moves,4,0)
        self.assertEqual(a.RATIOS[a.classify(pre,a.PRE,True,False)],F(1,16))
        self.assertEqual(a.RATIOS[a.classify(post,a.POST,True,True)],F(1,8))
        self.assertEqual(a.classify(a.Frame(1,moves,4,1),a.POST,True,True),a.B)
        self.assertRaises(ArithmeticError,a.classify,pre,a.PRE,False,False)
        self.assertRaises(ArithmeticError,a.classify,pre,a.POST,True,True)
        self.assertRaises(ArithmeticError,a.classify,post,a.PRE,True,True)
        self.assertRaises(ArithmeticError,a.classify,post,a.POST,True,False)

    def test_direction(self):
        self.assertEqual(a.FACTORS[a.B],a.Q1/a.Q0)
        self.assertEqual(a.FACTORS[a.C],(1-a.Q1)/(1-a.Q0))
        self.assertEqual(list(a.FACTORS),sorted(a.FACTORS,reverse=True))
        self.assertEqual(a.FACTORS[-2],1)
        self.assertEqual(a.Q0*a.FACTORS[0]+(1-a.Q0)*a.FACTORS[-1],1)

    def test_stopping(self):
        stream = a.Stream(a.PRE)
        for i in range(128):
            stream.update(i+1,0)
        self.assertTrue(stream.current() and stream.fixed_teacher())
        first = stream.first
        self.assertTrue(a.FACTORS[0]**(first-1)<960<=a.FACTORS[0]**first)
        for i in range(128,512):
            stream.update(i+1,a.C)
        self.assertFalse(stream.current() or stream.fixed_teacher())
        self.assertEqual(stream.first,first)
        self.assertRaises(ArithmeticError,stream.update,513,1)

    def test_no_gap_or_replay(self):
        for index,tag in ((1,0),(3,1),(2,None),(2,999)):
            stream = a.Stream(a.PRE)
            stream.update(1,0)
            self.assertRaises(ArithmeticError,stream.update,index,tag)
            self.assertRaises(ArithmeticError,stream.update,2,0)
            self.assertRaises(ArithmeticError,stream.current)

    def test_unpermitted(self):
        stream = a.Stream(a.POST)
        frame = a.Frame(1,(),0,0)
        self.assertRaises(ArithmeticError,stream.observe,1,frame,True,False)
        self.assertRaises(ArithmeticError,stream.observe,1,frame,True,True)
