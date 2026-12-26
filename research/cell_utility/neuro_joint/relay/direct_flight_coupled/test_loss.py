from fractions import Fraction as F
from unittest import TestCase
from .loss import (reduce_rows,transact,portfolio,counterfactual,shapes,value,POINTS)


class Loss(TestCase):
    def test_roots(self):
        self.assertEqual(shapes([0]*5),dict(zero=True))
        self.assertEqual(shapes([1,-2,1])["roots"],[["1/2","1/2"]])
        self.assertEqual(shapes([-1,2,-1])["intervals"],[["0","1/2",-1],["1/2","1",-1]])
        self.assertEqual(shapes([0,1,0])["roots"],[["0","0"],["1","1"]])
        low,high = shapes([-1,1,1])["roots"][0]
        self.assertTrue(0<F(high)-F(low)<=F(1,2**40))
        self.assertTrue(value([-1,1,1],F(low))<0<value([-1,1,1],F(high)))

    def test_scope(self):
        self.assertEqual(reduce_rows([(1,3,2,9)]),())
        self.assertEqual(reduce_rows([(1,3,2,12),(2,6,2,30),(3,3,2,12)]),((6,30),(3,12)))
        for rows in ([(1,6,2,30),(2,6,2,30)],[(2,6,2,37)],[(1,3,2,12),(1,3,2,15)]):
            with self.assertRaises(ValueError):
                reduce_rows(rows)

    def test_refund(self):
        tape = ((6,24),(3,15))
        self.assertEqual(transact(tape,[(1,0),(0,1)],"retry",True),(-13,39,50,2,0,0,1))
        self.assertEqual(transact(tape,[(0,1),(1,1)],"retry",True),(-8,24,30,1,0,1,1))
        self.assertEqual(transact(tape,[(0,0),(1,1)],"retry",True),(-32,0,30,1,1,0,1))
        self.assertEqual(transact(tape,[(1,1),(1,1)],"single",True),(15,39,22,2,0,0,0))

    def test_synthetic_exception(self):
        # Two adjacent double opportunities exceed the archive restriction.
        tape = [((6,36),(6,36))]
        p = F(1,100)
        one,two = [counterfactual(tape,"write",k,False,False)[0] for k in ("single","split")]
        r = p*(2-p)
        self.assertEqual(value(two,p),(1+r)*(36*r-21)-2)
        self.assertEqual(value(one,p),2*(36*p-11)-2)
        self.assertTrue(value(one,p)<value(two,p)<0)

    def test_shocks(self):
        tapes = [((6,36),)]*2
        risk = portfolio(tapes,"single",False)
        self.assertEqual(risk["loss"][2],["1/4","1/2"])
        for p in POINTS:
            for law in ("write","copy","window","session"):
                for mode in ("single","split","joint","retry"):
                    net = counterfactual(tapes,law,mode,False,True)[0]
                    available = p if law in ("window","session") or mode=="single" or (
                                    mode=="joint" and law=="write") else p*(2-p)
                    fee = {"single":11,"split":21,"joint":13,"retry":30-10*p}[mode]
                    self.assertEqual(value(net,p),2*(36*available-fee-2))

    def test_follow(self):
        tape = [((6,24),(3,15))]
        one = counterfactual(tape,"write","single",True,False)[0]
        for p in POINTS:
            self.assertEqual(value(one,p),p*24-11+p*(p*15-11)-2)
