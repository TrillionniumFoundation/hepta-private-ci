from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
from unittest import TestCase
from .events import first,word,scalar,winner_gap,limit,distance,tree,Node


class Events(TestCase):
    def test_brackets(self):
        for j in (1,2,3,2**32,word(.5),word(1.)):
            k,n = first(0,word(1.),lambda i:i>=j)
            self.assertEqual(k,j)
            self.assertLessEqual(n,63)
            self.assertEqual(word(scalar(k)),k)
        for b,r in product(((.125,-3.,.37),(-.25,0.,.0625)),(F(1,4),F(1,3))):
            k,n = limit(b,r)
            self.assertLessEqual(distance(b,scalar(k)),r*r)
            self.assertGreater(distance(b,scalar(k+1)),r*r)

    def test_rounding(self):
        a,t = 2.**-52,2.**-54
        b,u = [a,-1.,-2.],[0.,1.+a,0.]
        self.assertEqual(b[0]+u[0],b[1]+u[1])
        self.assertLess((b[0]-t)+u[0],(b[1]-t)+u[1])
        with self.assertRaises(ValueError):
            winner_gap(b,u,0,[0,1,2])
        self.assertEqual(winner_gap([1.,2.,3.],[0.,0.,0.],2,[0,1,2]),1)

    def test_shadowed(self):
        end = Node(4,4,0,())
        leaf = Node(2,5,10,(end,))
        root = Node(1,0,4,(leaf,))
        self.assertEqual(tree(root,3),(1,((2,((4,()),)),)))
        self.assertEqual(tree(root,4),tree(root,10))
        self.assertEqual(tree(root,4),(0,()))

    def test_capture(self):
        f = json.loads(Path(__file__).with_name("forest.json").read_bytes())
        self.assertEqual((f["knots"],f["events"]),(912,489))
        self.assertGreater(f["rows"]["min_gap"],4*2.**-37)
        self.assertEqual(scalar(f["top"]),f["max_t"])
        self.assertLessEqual(F(f["squared"]),F(f["radius"])**2)
        self.assertGreater(F(f["beyond"]),F(f["radius"])**2)
