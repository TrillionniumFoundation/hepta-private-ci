from fractions import Fraction as F
from unittest import TestCase
from .game import solve,verify,round_tickets,joint
from .lottery import draw


class Test(TestCase):
    def test_information(self):
        matrix = [[(0,1),(1,0)]]
        p,y,v,_ = solve(matrix)
        self.assertEqual(p,{(0,):F(1,2),(1,):F(1,2)})
        self.assertEqual(v,F(1,2))
        self.assertEqual(sum(w*min(joint(matrix,a)) for a,w in p.items()),0)
        with self.assertRaises(ValueError):
            verify(matrix,p,[F(1),F(0)],v)
        with self.assertRaises(ValueError):
            verify(matrix,{(0,):F(1)},y,v)

    def test_separable(self):
        panels = [[(-5,3,6),(-1,5,-4),(2,1,-2)],[(-7,5,3),(-9,-4,7),(4,-7,3)]]
        actions = [(i,j) for i in range(3) for j in range(3)]
        self.assertEqual(solve(panels)[2],solve([[joint(panels,k) for k in actions]])[2])
        self.assertEqual(solve([[(2,2,2)]*11])[2],2)

    def test_tickets(self):
        p = {(i,):F(1,3) for i in (2,1,0)}
        table,tv = round_tickets(p)
        self.assertEqual(sum(draw(table,j)==(0,) for j in range(256)),86)
        self.assertEqual(tv,F(1,384))
        with self.assertRaises(ValueError):
            draw(table,256)

    def test_seven(self):
        matrix = [[tuple(int(i==j) for i in range(7)) for j in range(7)]]
        p,y,v,_ = solve(matrix)
        self.assertEqual(v,F(1,7))
        self.assertEqual(y,[F(1,7)]*7)
        self.assertEqual(len(p),7)