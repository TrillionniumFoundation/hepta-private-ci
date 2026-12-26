from fractions import Fraction as F
from unittest import TestCase

from .distribution import clean,forward,suffix,delta,stream


class Context:
    canonical = staticmethod(str)

    @staticmethod
    def initial(pub):
        return dict(tick=0,charges=0.)

    @staticmethod
    def legal(pub,s):
        return [True,s["tick"]<1,False,False,True,True]

    @staticmethod
    def due_request(pub,s,a):
        return None

    @staticmethod
    def successor(pub,s,a,observation):
        return dict(tick=s["tick"]+1,charges=.125)

    @staticmethod
    def posterior(s):
        return .75

    @staticmethod
    def predict(pub,s):
        return dict(q=[0,2,99,0,1,1])


class Stop(Context):
    @staticmethod
    def predict(pub,s):
        return dict(q=[0,0,0,0,0,0])


class Exact(TestCase):
    def test_order(self):
        pmf,nodes,tree = forward(Context,{},Context,Context)
        self.assertEqual(tree,(1,((4,()),)))
        self.assertEqual(pmf,{(F(7,8),2):F(1,4),(F(-9,8),2):F(3,4)})
        self.assertEqual(suffix(Context,{},Context,tree),pmf)
        early,other,cut = forward(Context,{},Context,Stop,nodes)
        self.assertEqual((early,cut),({(0,1):1},(0,())))
        with self.assertRaisesRegex(ValueError,"prefix"):
            forward(Context,{},Context,Context,other)

    def test_equal_mean_different_joint(self):
        a = {(F(1),1):F(1,2),(F(-1),3):F(1,2)}
        b = {(F(1),3):F(1,2),(F(-1),1):F(1,2)}
        self.assertEqual(len(delta(a,b)),4)
        data = list(stream([[(0,a),(2,b)]],3))
        self.assertEqual([row["term_count"] for row in data if row["kind"]=="endpoint"],[2,4,2])
        for q,expect in [(0,a),(1,a),(2,b),(3,b)]:
            total = {}
            for t in data:
                if t["kind"]!="delta" or t["parameter_word"]>q:
                    continue
                def frac(x):
                    return F(int(x["numerator"]),int(x["denominator"]))
                key = frac(t["reward"]),t["calls"]
                total[key] = total.get(key,0)+frac(t["mass_change"])
            self.assertEqual(clean(total),expect)

    def test_reject(self):
        with self.assertRaises(ValueError):
            clean({(0,1):F(2),(1,2):-1})
        with self.assertRaises(ValueError):
            list(stream([[(1,{(0,1):F(1)})]],3))
