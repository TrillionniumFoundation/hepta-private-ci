from fractions import Fraction as F
from types import SimpleNamespace
import unittest
import numpy as np
from .priced import PRICES, occupancy, seal, targets, weights
from .train import choose, ARMS, TAGS


class Prices(unittest.TestCase):
    def test_exact_teaching(self):
        # A read reveals a binary label. Every further observation costs exactly one more call.
        risk = SimpleNamespace(COST=F(1,100),terms=lambda fee,eta:(1,0,0))
        law = {"masks":[[True]*6]+[[True,False,False,False,True,True]]*2}
        edges = [{k:[(F(1,2),1,0),(F(1,2),2,0)] for k in (1,2,3)},{},{}]
        graph = dict(keys=[(i,0) for i in range(3)],edges=edges)
        world = dict(law=law,phi=np.zeros((3,53)),augmented=graph,
                     posterior=[F(1,2),F(2,5),F(3,5)],
                     teacher=bytes((1,4,5)),restricted_value=F(18,100),
                     targets=[[F(19,100)]*3,[None]*3,[None]*3])
        for l in (*PRICES,F(19,100)):
            actions,labels,value = targets(SimpleNamespace(risk=risk),world,l)
            self.assertEqual(labels[0],[F(19,100)-l]*3)
            self.assertEqual(value,max(-l-F(1,100),F(18,100)-2*l))
            self.assertEqual(sum(occupancy(graph,actions)),1+int(l<F(19,100)))
            self.assertEqual(actions[0],int(l<F(19,100)))

    def test_attribution(self):
        allowed = np.array([[True,True],[True,False],[False,False]])
        scalar,mixed = weights(allowed,[1,F(1,4),0],4)
        self.assertEqual(scalar,1/12)
        self.assertGreater(mixed[0],scalar)
        self.assertLess(mixed[1],scalar)
        self.assertAlmostEqual(mixed @ allowed.sum(axis=1),.25)
        _,fallback = weights(allowed,[0,0,1],4)
        np.testing.assert_allclose(fallback,scalar)
        self.assertRaises(ValueError,occupancy,{"edges":[{1:[(1,0,0)]}]},[1])
        self.assertRaises(ValueError,seal,np.ones((3,53)),F(1))

    def test_budget_then_order(self):
        menu = ["e6"]+[arm+"_"+k for arm in ARMS for k in "abc"]
        metrics = {}
        for key in menu:
            for tag in TAGS:
                imp = int(key!="e6")
                metrics[key+tag] = dict(J=imp+int(key.endswith("b")),mean=imp,pooled_CVaR95=1,
                                        calls=1+int(key.endswith("b"))+int(bool(tag) and imp))
        selected,free = choose(menu,metrics)
        for name in ARMS:
            self.assertEqual(selected[name],name+"_a")
            self.assertEqual(selected[name+"_cut"],"e6_cut")
            self.assertEqual(free[name],name+"_b")
