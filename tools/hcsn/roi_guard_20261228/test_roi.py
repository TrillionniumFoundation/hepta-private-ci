"""No archives needed. Exhaustively verify a small paired comparison with rational tape weights."""
from fractions import Fraction as F
from itertools import product
from math import prod
import unittest

import numpy as np

from .gate import Interval,allows,context,exact_gate,no_information
from .model import initial,replay,select,update
from .paired import coupled
from .tree import U,cost_index,fixed_tape,integrate


def tag(a=1,b=2,hit=0,fee=.2,version="v1"):
    return context([1],[hit],[[.1]*4,[fee]*4],[[True]*4,[True]*3+[False]],a,b,version)


class TestGate(unittest.TestCase):
    def test_identity(self):
        record = Interval(tag(),4,F(1),F(2),F(4),F(2),F(1))
        self.assertTrue(allows(record,tag(),4,F(1),F(2)))
        for changed in (tag(2,1),tag(1,0),tag(hit=1),tag(fee=.21),tag(version="v2")):
            self.assertFalse(allows(record,changed,4,F(1),F(2)))
        self.assertFalse(allows(record,tag(),4,F(1),F(3)))
        self.assertFalse(allows(record,tag(),5,F(1),F(2)))
        self.assertFalse(allows(record,tag(),4,1.,2.))
        for proposal in (4,1,True,-1):
            with self.assertRaises(ValueError):
                tag(b=proposal)

    def test_strict_fee_rule(self):
        # Extra success 3, fees 3 vs 2. Paired margins 2 and 1. Separate bounds give -1.
        self.assertTrue(exact_gate(3,1,10))
        self.assertFalse(exact_gate(3,1,10,1))
        self.assertFalse(exact_gate(3,2,10))
        self.assertFalse(exact_gate(-1,-1,10))
        self.assertTrue(exact_gate(-1,-2,10))
        with self.assertRaises(ValueError):
            exact_gate(3,1,0)
        with self.assertRaises(ValueError):
            Interval(tag(),1,F(2),F(1),F(2),F(3),F(1))

    def test_support(self):
        self.assertEqual(no_information(F(1,5),F(1,2),True,1,F(1)),F(-7,10))
        self.assertEqual(no_information(F(1,5),F(0),False,3,F(2)),F(-24,5))
        with self.assertRaises(ValueError):
            no_information(F(1,5),F(1,4),False,3,F(2))

    def test_past_only(self):
        f = np.full((1,7,4),.2)
        masks = np.ones_like(f,bool)
        future = np.zeros((1,7))
        x = replay(future,f,masks)
        future[:,3:] = 1
        y = replay(future,f,masks)
        for before,after in zip(x,y,strict=True):
            np.testing.assert_array_equal(before[:,:4],after[:,:4])
        self.assertTrue(np.any(x[0][:,4:]!=y[0][:,4:]))
        self.assertEqual(select(np.full((1,4),.2),f[:,0],masks[:,0]).item(),0)

    def test_unsupported_precision(self):
        with self.assertRaises(ValueError):
            cost_index(np.array([2.**-62]))
        with self.assertRaises(ValueError):
            cost_index(np.array([np.inf]))


class TestSmallTree(unittest.TestCase):
    def setUp(self):
        self.prices = np.array([[[.16,.21,.1,.1],[.43,.38,.2,.4],[.45,.45,.1,.1]]])
        self.rates = np.array([[[.12,.88,.35,.65],[.88,.12,.35,.65],[.35,.65,.12,.88]]])
        self.legal = np.tile([True,True,False,False],(1,3,1))
        self.states = replay(np.zeros((1,3)),self.prices,self.legal)[0]

    def payoff(self,tape,first):
        act = first
        state = self.states[:,0]
        income,fee = 0,F(0)
        for t in range(3):
            obs = tape[t,act-1] if act else 0
            if act:
                fee += F(float(self.prices[0,t,act-1]))
            income += obs
            state,score = update(state,np.array([act]),np.array([obs]))
            if t<2:
                # Separate tie-handling check against the array implementation.
                net = [0.]+[score[0,j]-self.prices[0,t+1,j] for j in range(2)]
                act = max(range(3),key=net.__getitem__)
        return int(income),fee

    def test_all_64_potential_outcomes(self):
        lut,val,_ = integrate(self.states,self.rates,self.prices,self.legal,3)
        self.assertEqual(int(lut[0,0,3]),-1)
        expected = [F(0)]*3
        loss = [F(0)]*3
        for draws in product([0,1],repeat=6):
            tape = np.array(draws).reshape(3,2)
            prob = prod(F(round(float(q if y else 1-q)*100),100)
                        for q,y in zip(self.rates[0,:,:2].ravel(),draws,strict=True))
            actual = fixed_tape(self.states,np.pad(tape,((0,0),(0,2)))[None],
                                self.prices,self.legal,3)[3]
            payouts = []
            for root in (0,1,2):
                hits,cost = self.payoff(tape,root)
                index = lut[0,0,root]
                self.assertEqual(F(actual.success[index],U),hits)
                self.assertEqual(F(actual.fee[index],U),cost)
                expected[root] += prob*(hits-F(3,2)*cost)
                payouts.append([hits-cost,hits-2*cost])
            bad = [p<q for p,q in zip(payouts[1],payouts[2],strict=True)]
            for j,event in enumerate(bad+[any(bad)]):
                if event:
                    loss[j] += prob
        for root in (0,1,2):
            value = val.net(3)[lut[0,0,root]]
            self.assertEqual(F(value,2*val.denominator),expected[root])
        den,exp,losses = coupled(self.states,self.rates,self.prices,self.legal,3,
                                 *[np.array([x]) for x in (0,0,1,2)])
        for j in range(3):
            self.assertEqual(F(losses[j][0],den),loss[j])
        self.assertEqual(F(exp[0][0]+exp[1][0],2*den*U),expected[1]-expected[2])

    def test_identical_action_has_zero_pathwise_risk(self):
        _,exp,loss = coupled(self.states,self.rates,self.prices,self.legal,3,
                              *[np.array([x]) for x in (0,0,1,1)])
        for value in exp+loss:
            self.assertEqual(value[0],0)


if __name__=="__main__":
    unittest.main()
