from fractions import Fraction as F
from itertools import product
from math import log1p
from random import Random
from unittest import TestCase
from .weights import Q,W,State,lattice,predict,reserve,rational,gradient


class Test(TestCase):
    def test_ties(self):
        self.assertEqual(lattice((F(1,3),)*3),(Q//3+1,Q//3,Q//3))
        self.assertEqual(predict((W//2,)*2,[(Q,0,0),(Q-1,0,1)]),(Q,0,0))
        with self.assertRaises(ValueError):
            predict((1,W),[(Q,0,0),(0,Q,0)])
        with self.assertRaises(ValueError):
            predict((W//2,)*2,[(Q,-1,1),(0,Q,0)])

    def test_small_faces(self):
        face = [(a*Q//4,(4-a)*Q//4,0) for a in range(5)]
        for pair in product(face,repeat=2):
            for w0 in (1,W//2,W-1):
                for y in range(3):
                    for d in (2,4):
                        w = (w0,W-w0)
                        u = reserve(w,pair,y,d)
                        self.assertEqual(u,rational(w,pair,y,d))
                        self.assertEqual(sum(u),W)
                        self.assertGreater(min(u),0)

    def test_paths(self):
        rng = Random(551)
        state = State(4)
        for step in range(100):
            opts = []
            for i in range(4):
                a,b = sorted(rng.randrange(Q+1) for j in range(2))
                opts.append((a,b-a,Q-b))
            m = state.w["step4"]
            pred = state.forecast(opts)
            with self.assertRaises(ValueError):
                state.forecast(opts)
            state.settle(step%3)
            self.assertEqual(state.w["lag"],m)
            for w in state.w.values():
                self.assertEqual(sum(w),W)
                self.assertGreaterEqual(min(w),0)
            self.assertEqual(sum(pred["gradient"]),Q)
            with self.assertRaises(ValueError):
                state.settle(step%3)
        self.assertEqual(gradient((W//2,)*2,[(Q,0,0),(0,Q,0)],0),(5*W//8,3*W//8))

    def test_step_limit(self):
        eps = .001
        g = 4*eps
        self.assertLess(log1p(g*.26),.26*(g-2*eps**2))
        self.assertGreater(log1p(g*.25),.25*(g-2*eps**2))
