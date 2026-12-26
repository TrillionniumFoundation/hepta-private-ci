from fractions import Fraction as F
from random import Random
from unittest import TestCase

from . import project as x


class Invariance(TestCase):
    def test_small(self):
        rng = Random("synthetic")
        for _ in range(20):
            w = x.o.law.panel.draw(rng,128,2)
            for actor in (0,56,117,126):
                frames,bill = x.bank.execute(w,actor)
                for mode in x.MODES:
                    use = mode==x.POST
                    self.assertEqual(x.project(frames[use],mode,True,use),x.expected(w,mode))

    def test_extra(self):
        empty = x.a.Frame(1,(),0,None)
        self.assertRaises(ArithmeticError,x.project,empty,x.PRE,True,False)
        move = (x.a.s.z.READ,(0,1,0,0,0,0))
        # A teacher outside the bank can decline the first compatible item, losing a true positive.
        decline = x.a.Frame(1,(move,),0,0)
        commit = x.a.Frame(1,(move,),1,1)
        self.assertEqual(x.project(decline,x.POST,True,True),"S1")
        self.assertEqual(x.project(commit,x.POST,True,True),"B")
        self.assertRaises(ArithmeticError,x.project,commit,x.POST,True,False)
        self.assertRaises(ArithmeticError,x.project,commit,x.PRE,True,False)

    def test_bound(self):
        for mode in x.MODES:
            b = x.probabilities(F(1),mode)
            c = x.probabilities(F(0),mode)
            for sizes in x.bank.SIZES:
                for q in (F(0),F(1,3),x.a.Q0):
                    ps = x.probabilities(q,mode,sizes)
                    self.assertEqual(sum(ps),1)
                    self.assertLessEqual(sum(w*x.a.factor(x.likelihood(k,mode)) for k,w in
                                             zip(x.letters(mode),ps,strict=True)),1)
            for tag,r,t in zip(x.letters(mode),b,c,strict=True):
                self.assertEqual(x.likelihood(tag,mode),t/r if r else None)
