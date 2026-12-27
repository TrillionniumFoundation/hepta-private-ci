from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_cancel_prior_clock8.test_clock8 import exact
from ..direct_cancel_wealth18.weights import lattice
from .blend import (MODES,extreme,weight,reports,gains)
from .squares import Plus,join,lifted,send


class TestHedge(TestCase):
    def test_formulas(self):
        for t,i,j in product(range(3),repeat=3):
            m,u = i+j,i*i+j*j
            g = exact(7,t,i,j,True)
            h = -exact(7,t,i,j,False)
            stats = gains(7,t,m,u)
            for mode,(gain,loss) in zip(MODES,stats,strict=True):
                b = F(*weight(mode,t,m,u))
                self.assertEqual(gain,b*(2-b)*g)
                self.assertEqual(loss,b*b*h)
            if m:
                self.assertEqual(F(*weight("exact",t,m,u)),g/(g+h))

    def test_same_count(self):
        a = reports((7,1,0),(0,0,0),(0,2,0),4)
        b = reports((7,1,0),(0,0,0),(0,2,0),2)
        self.assertEqual(a[:2],b[:2])
        self.assertNotEqual(a[2],b[2])
        self.assertEqual(a[3],b[3])
        self.assertEqual(a[2],a[3])
        self.assertEqual(F(*weight("exact",0,2,4)),F(1,2))
        self.assertEqual(F(*weight("exact",0,2,2)),F(10,19))

    def test_bounds(self):
        best = {0:0}
        for _ in range(7):
            table = {}
            for previous,total in best.items():
                for x in range(9):
                    index = previous+x
                    table[index] = max(table.get(index,0),total+x*x)
            best = table
        self.assertEqual(best,{m:extreme(m) for m in range(57)})
        for m in range(57):
            for t in range(9):
                prior = (4,0,4)
                own,remote = (t,0,0),(0,0,m)
                u = extreme(m)
                rows = reports(prior,own,remote,u)
                for mode,row in zip(MODES,rows,strict=True):
                    b = F(*weight(mode,t,m,u))
                    loc = F(4+t,8+t)
                    shared = F(4+t,8+t+m)
                    first = loc+b*(shared-loc)
                    self.assertEqual(row,lattice((first,F(0),1-first)))
        with self.assertRaises(ValueError):
            extreme(57)

    def test_tree(self):
        tree = Plus()
        for epoch in range(1,5):
            owners = [{"1":(min(epoch*c,8),0,0),"2":(0,min(epoch*2,8),0),"3":(0,0,0)}
                      for c in range(8)]
            tree.exchange(epoch,owners)
            for i in range(8):
                data = join([lifted(r) for j,r in enumerate(owners) if i!=j])
                self.assertEqual(tree.lifted[i],data)
        self.assertEqual(tree.finish()["wire"],4*644)
        self.assertEqual(tree.extra_wire,4*700)
        full = join([lifted(r) for r in owners])
        self.assertEqual(full[1][1],512)
        self.assertEqual(send(full,5),(full,50))

    def test_empty(self):
        zero = (0,0,0)
        rows = reports((4,4,0),zero,zero,0)
        self.assertEqual(len(set(rows)),1)
        self.assertEqual(gains(4,0,0,0),((F(0),F(0)),)*4)
