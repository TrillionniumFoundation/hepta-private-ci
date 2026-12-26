from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_flight_uniform.solve import replay
from .policy import action_trees,sequence,compile_policy,frame,recover,PROPOSED
from .game import single,BOUND,vector,rates
from .run import tariff


class Margin(TestCase):
    def test_old(self):
        for i in range(301):
            p = F(i,300)
            self.assertLessEqual(single(p),BOUND)
            self.assertEqual(single(p)==BOUND,p==F(1,3))
        self.assertEqual(max(single(0),single(1)),F(-1,4))

    def test_frames(self):
        for n in (2,3,4):
            frames = set()
            for rows in action_trees(n):
                wire = frame(rows)
                model,echo = recover(wire)
                frames.add(wire)
                self.assertEqual(model,rows)
                self.assertEqual(echo,wire[:1])
            self.assertEqual(len(frames),n**3*(n+n*n)**(n-2))
        for raw in (b"",bytes([18]),bytes([18,8]),bytes([19,0,0,0]),bytes([20,255,255])):
            with self.assertRaises(ValueError):
                recover(raw)

    def test_cyclic(self):
        for h in range(1,7):
            self.assertEqual(compile_policy(PROPOSED,0,h),sequence(2 if h>1 else 0,h))
            self.assertEqual(compile_policy(PROPOSED,1,h),sequence((1<<h)-1,h))
        for rows in action_trees(3):
            for root in (0,1):
                bits = compile_policy(rows,root,4)
                for tape in product((0,1),repeat=4):
                    state = root
                    node = 0
                    for response in tape:
                        action = bits>>node&1
                        self.assertEqual(action,rows[state][0])
                        state = rows[state][1+response*action]
                        node = 3*node+1+action*(1+response)

    def test_linear(self):
        q = (4,2,2,26,48)
        first,second = sequence(2),sequence(1)
        a,b = (vector(q,v) for v in (first,second))
        u,v = (replay(q[:4],False,k) for k in (first,second))
        base,ref,_ = rates(q)
        for h in range(8):
            self.assertEqual(min(base+(2*u[1][h]+v[1][h])/3,ref-(2*u[0][h]+v[0][h])/3),
                             (2*a[h]+b[h])/3)

    def test_cost(self):
        terms = tariff(F(2,3),4,3)
        self.assertEqual(terms["approved"]["uses"],7)
        self.assertEqual(terms["approved"]["rotate"],19)
        self.assertEqual(terms["approved"]["writes"],31)
        self.assertIsNone(terms["field"]["uses"])
