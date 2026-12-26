import unittest

import numpy as np

from ticket_env import CREATE,STOP,LIST
from ticket_fit import Q,init,padded
from ticket_proof import local,types
import ticket_match as m
import ticket_orders as o


class Match(unittest.TestCase):
    def setUp(self):
        self.rows = [(local(g,old,eq),j%3) for j,(g,old,eq) in enumerate(types())]
        self.panel = padded(self.rows)

    def test_directional_derivative(self):
        rng = np.random.default_rng(5500)
        for arch in m.ARCH:
            for loss in m.OBJECTIVES:
                w = m.start(arch,541)
                if arch=="linear":
                    w += rng.normal(size=w.shape)
                else:
                    # Move silent padded rows away from ReLU kinks too.
                    w[1] += rng.normal(size=w[1].shape)
                    w[3] += rng.normal(size=w[3].shape)
                a = [w] if arch=="linear" else (w if arch=="train" else w[2:])
                vec = [rng.normal(size=x.shape) for x in a]
                fun = lambda: m.derivatives(*self.panel,w,loss,arch,2*len(self.rows))
                _,g = fun()
                exact = sum(np.sum(e*v) for e,v in zip(g,vec,strict=True))
                h = 1.e-7
                for x,v in zip(a,vec,strict=True):
                    x += h*v
                plus = fun()[0]
                for x,v in zip(a,vec,strict=True):
                    x -= 2*h*v
                minus = fun()[0]
                self.assertAlmostEqual(exact,(plus-minus)/(2*h),places=5,msg=arch+loss)

    def test_padding_excluded(self):
        x,y,valid = self.panel
        scores = np.ones(valid.shape)
        for loss in m.OBJECTIVES:
            cost,d = m.response(scores,y,valid,loss)
            more,dr = m.response(np.where(valid,scores,1e5),y,valid,loss)
            np.testing.assert_array_equal(cost,more)
            np.testing.assert_array_equal(d,dr)
            self.assertTrue(np.all(d[~valid]==0))
            if loss!="point":
                np.testing.assert_allclose(d.sum(1),0,atol=1e-14)

    def test_normal_equations(self):
        for loss in ("pair","point"):
            for arch in ("linear","frozen"):
                w,_,d = m.solve(self.rows,542,loss,arch)
                self.assertLess(d["residual"],1e-11)
                self.assertLess(m.measure(self.rows,w,loss,arch)["grad_l2"],1e-6)
                if arch=="linear":
                    other,_,_ = m.solve(self.rows,542,loss,arch,True)
                    np.testing.assert_array_equal(w,other)

    def test_frozen_hidden_layer(self):
        w = init(542)
        changed = m.optim(self.rows,542,"pair","frozen",epochs=2)
        for a,b in zip(w[:2],changed[:2],strict=True):
            np.testing.assert_array_equal(a,b)
        self.assertFalse(np.array_equal(w[2],changed[2]))

    def test_refuse_wrong_analytic_problem(self):
        for arg in (("pair","train"),("ce","linear")):
            with self.assertRaises(ValueError):
                m.design(self.rows,*arg,541)

    def test_support_and_minimality(self):
        for g,old,match in types():
            for loaded in (False,True):
                x = local(g,old,match,loaded=loaded)
                expected = np.zeros(len(x),int)
                expected[CREATE] = int(g>0 and old<0 and loaded)
                np.testing.assert_array_equal(o.feature(x),expected)
        for w in (np.zeros(64,dtype="<i8"),init(543)):
            d = o.bounds(o.reader(w))
            self.assertLess(max(o.bounds(o.reader(w,d["up"]))["before"]),0)
            self.assertGreater(min(o.bounds(o.reader(w,d["down"]))["before"]),0)
            if d["up"]:
                self.assertEqual(max(o.bounds(o.reader(w,d["up"]-1))["before"]),0)
            if d["down"]:
                self.assertEqual(min(o.bounds(o.reader(w,d["down"]+1))["before"]),0)


if __name__=="__main__":
    unittest.main()
