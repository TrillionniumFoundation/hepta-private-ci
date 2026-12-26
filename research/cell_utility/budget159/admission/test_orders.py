from fractions import Fraction as F
from unittest import TestCase
from ..dominance.test_numeric import Exact as Base,pmf
from .orders import COUNT,KINDS,policies
from .pool import Pool,mix


class Exact(Base):
    @staticmethod
    def interval(value):
        return [float(value),float(value)]


class Orders(TestCase):
    def test_retention(self):
        law = {0:pmf([-1],3),1:pmf([0]),2:pmf([2],2)}
        table = policies(0,{1:1,2:2,7:2},law,True)
        first = table["first"][0][-1]
        self.assertEqual(first,{0:30240,1:5040,2:5040})
        self.assertEqual(table["single"][0][-1],{1:20160,2:20160})
        self.assertEqual(table["replace"][0][-1],{0:COUNT})
        self.assertEqual(table["joint"][0][-1][1],5040)
        self.assertGreater(table["joint"][0][-1][2],5040)
        self.assertGreater(table["replace"][1][1][1,0],0)

    def test_not_average(self):
        a = mix({1:COUNT//4,2:COUNT*3//4},{1:pmf([-1]),2:pmf([1],3)})
        self.assertEqual(a["calls"],F(5,2))
        self.assertEqual(a["mean"],F(1,2))
        self.assertEqual(Exact.metrics(a["payoff"],a["calls"],1)["pooled_CVaR95"],1)

    def test_same_base(self):
        law = {"a":pmf([-1,0,1],2)}
        p = Pool(Exact)
        p.add(policies("a",{},law),law)
        d = p.report(False)
        for k in KINDS:
            self.assertEqual(d[k][0]["values"],d[k][-1]["values"])
            self.assertEqual(d[k][3]["different_orders"],0)

    def test_conditional(self):
        law = {0:pmf([-1],3),1:pmf([0]),2:pmf([2],2)}
        paths = policies(0,{1:1,2:2},law)
        p = Pool(Exact)
        p.add(paths,{**law,2:pmf([-2],2)})
        d = p.report(False)
        self.assertEqual(d["joint"][1]["probability"]["J_down"],.125)
        self.assertEqual(d["single"][-1]["different_orders"],.5)
