from itertools import combinations
import unittest
from .desk_graph import Node,encode,decode


class Observe(unittest.TestCase):
    def node(self,m="clique"):
        return Node([[int(a==x%5) for a in range(5)] for x in range(60)],m)

    def test_bridge(self):
        for rule in ("clique","component"):
            n = self.node(rule)
            for edge in combinations(range(5),2):
                n.learn(edge,True)
            self.assertEqual(n.group(0),tuple(range(5)))
            n.learn((0,5),True)
            self.assertEqual(bool(n.group(0)),rule=="clique")
            for edge in combinations(range(5,10),2):
                n.learn(edge,False)
            self.assertEqual(len(n.pop()),11)
            self.assertFalse(n.learn((0,5),True))
            self.assertFalse(n.pop())

    def test_multiple(self):
        n = self.node()
        for ids in (range(5),range(4,9)):
            for edge in combinations(ids,2):
                n.learn(edge,False)
        self.assertEqual(n.group(4),())
        self.assertEqual(n.decide(0,4,8),(4,()))
        self.assertEqual(n.decide(1,4,8),(3,tuple(range(4,9))))

    def test_packet(self):
        b = encode(8,7,0,{(2,3),(1,7)})
        self.assertEqual(decode(b,8,7,0),[(1,7),(2,3)])
        for bad in (b"",b[:-1],b+b[16:],b[:18]+b[16:18],b[:-1]+b"\x40"):
            with self.assertRaises(ValueError):
                decode(bad,8,7,0)
        with self.assertRaises(ValueError):
            decode(b,7,7,0)
