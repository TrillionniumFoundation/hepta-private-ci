import unittest
from itertools import permutations
from .desk_pipe import proof
from .desk_node import encode,parse,facts,merge,decide,HUB
from .desk_online import action,ranking


class Sockets(unittest.TestCase):
    def test_unobserved(self):
        facts = {(12,3),(19,8)}
        wire = encode(1,0,HUB,facts)
        self.assertEqual(proof(wire,1,0,facts),facts)
        for t,i,z in [(0,0,facts),(2,0,facts),(1,1,facts),(1,0,set()),(1,0,{(12,3)})]:
            self.assertRaises(ValueError,proof,wire,t,i,z)

    def test_shape(self):
        f = {(0,0)}
        s = encode(1,HUB,0,f)
        self.assertRaises(ValueError,parse,s+b"!",1,HUB,0)
        self.assertEqual(len(encode(1,HUB,0,set())),16)
        for data in (b"x",bytes((60,0)),bytes((1,10)),bytes((1,1,1,1)),bytes((1,1,0,1))):
            self.assertRaises(ValueError,facts,data)
        st = [0]*60
        merge(st,f)
        self.assertRaises(ValueError,merge,st,{(0,5)})

    def test_equivalent(self):
        for row in permutations(range(5)):
            rank = ranking(row,"five")
            for x in range(5):
                self.assertEqual(decide(bytes(row),1<<x,set()),action(rank,1<<x,0))
                self.assertEqual(decide(bytes(row),0,{x}),action(rank,0,1<<x))
