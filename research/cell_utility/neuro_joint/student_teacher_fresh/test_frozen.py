from fractions import Fraction as F
from itertools import combinations
from types import SimpleNamespace as NS
from unittest import TestCase

from . import replay as r


class AlternativeTargets(TestCase):
    def test_certificate(self):
        data = r.bound.proof()
        self.assertEqual([F(d["net"]) for d in data.values()],[F(23,100),F(29,75),F(7,15)])
        for cap in (1,2,3):
            hits,reads = 0,0
            for good in combinations(range(4),2):
                calls = []
                def take(i):
                    calls.append(i)
                    return r.g.host.Visible(False,i in good,i not in good,0,0,0)
                selected = r.control("first_compatible","cancel",(False,)*4,cap,take)
                self.assertEqual(len(calls),min(min(good)+1,cap))
                row = r.doubled((set(selected),set(calls),4),tuple((i,) for i in good),cap)
                self.assertLessEqual(row["correct"],1)
                hits += row["correct"]
                reads += row["reads"]
            self.assertEqual(F(hits,12),F(data[str(cap)]["hit"]))
            self.assertEqual(F(reads,12),F(data[str(cap)]["reads"]))

    def test_counterfactual_is_really_the_same_observation(self):
        item = NS(name="Jacket",options={"color":"red"})
        roster = ("first","second")
        orders = {k:NS(status="delivered",items=[item]) for k in roster}
        worlds = [r.d.questions(roster,k,item,orders) for k in roster]
        for cases,duplicate,plural in worlds:
            self.assertEqual((duplicate,plural),(1,1))
            self.assertEqual(cases["blind"].answers,(("first",),("second",)))
            self.assertEqual(cases["every"].answers,(roster,))
        left,right = [cases for cases,_,_ in worlds]
        self.assertEqual(left["blind"],right["blind"])
        self.assertEqual(left["color"].request,right["color"].request)
        self.assertNotEqual(left["color"].answers,right["color"].answers)

    def test_controls(self):
        rows = (r.g.host.Visible(False,True,False,0,0,1),
                r.g.host.Visible(False,True,False,1,1,1),
                r.g.host.Visible(False,False,True,1,1,0))
        for name in r.RULES:
            self.assertEqual(r.control(name,"cancel also",(False,)*3,3,rows.__getitem__),(1,))
            self.assertEqual(r.control(name,"cancel",(False,)*3,3,rows.__getitem__),
                             ((0,) if name=="first_compatible" else (1,)))
        self.assertEqual(len(set(r.PRIMARY)),15)
        self.assertNotIn(r.MAIN,r.PRIMARY)
        self.assertEqual(len(set(r.ARMS)),29)

    def test_prior_overlap(self):
        keys = r.d.previous(r.d.DEV)
        for seed in keys:
            with self.assertRaises(ArithmeticError):
                r.d.previous(seed)
