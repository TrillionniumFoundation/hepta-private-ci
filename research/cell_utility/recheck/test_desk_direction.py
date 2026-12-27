from itertools import permutations
import unittest
from .desk_direction import Directed,wire,parse

SCORES = [[float(j==i%5) for j in range(5)] for i in range(60)]


class Direction(unittest.TestCase):
    def test_packet(self):
        e = {(3,2),(2,3)}
        self.assertEqual(parse(wire(3,0,1,e),3,0,1),sorted(e))
        for bad in (wire(3,0,1,{(1,1)}),wire(3,0,1,{(60,2)}),wire(3,1,0,e),b""):
            with self.assertRaises(ValueError):
                parse(bad,3,0,1)

    def test_missing_reverse(self):
        n = Directed(SCORES,"both")
        for a,b in permutations(range(5),2):
            if a!=4:
                n.learn((a,b),False)
        self.assertFalse(n.group(0))
        n.decide(1,0,4)
        self.assertFalse(n.group(4))
        n.decide(0,4,1)
        self.assertEqual(n.group(4),tuple(range(5)))
        self.assertEqual(n.pop(),{(4,0),(4,1)})

    def test_one_center(self):
        n = Directed(SCORES,"both")
        for i in range(5):
            for j in range(5,10):
                if i==2:
                    n.learn((j,i),False)
                if j==7:
                    n.learn((i,j),False)
        for r in (range(5),range(5,10)):
            for p in permutations(r,2):
                n.learn(p,False)
        self.assertEqual(len(n.sym.edges),21)
        for x in range(10):
            self.assertEqual(n.group(x),tuple(range((x//5)*5,(x//5+1)*5)))

    def test_three_vertex_rules(self):
        arcs = list(permutations(range(3),2))
        for mask in range(64):
            edges = [v for i,v in enumerate(arcs) if mask>>i&1]
            weak = len({a for a,b in edges})==3 and len({frozenset(e) for e in edges})==3
            for order in (edges,edges[::-1]):
                n = Directed(SCORES,"out")
                for e in order:
                    n.learn(e,False)
                self.assertEqual(len(n.weak.edges),3 if weak else 0)
                self.assertEqual(len(n.sym.certified),3 if mask==63 else 0)
