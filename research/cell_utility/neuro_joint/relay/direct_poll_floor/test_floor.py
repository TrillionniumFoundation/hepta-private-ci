from fractions import Fraction as F
import unittest
from .compact import step,advance,bundle,select
from .receiver import answer,robust,sufficient,fixed
from .simplex import maximize,certificate,dot
from ..direct_poll_edge.bridge import feed


def example():
    tapes = [[(("poll",0,2),[(0,0,0,0)],bytes([i])),
              (("assign",0,i),[(0,2,1,0),(i*30,2,1,1)],None)] for i in range(2)]
    return [[feed((bytes([j^k]),),t,[1]) for j,t in enumerate(tapes)] for k in range(2)]


class Test(unittest.TestCase):
    def test_linear(self):
        x,y,n = maximize([[2,1],[1,2]],[1,1],[1,1])
        self.assertEqual(x,[F(1,3)]*2)
        self.assertEqual(y,x)

    def test_randomization(self):
        items = ([10,-10,-30],[10,-30,-10],[-5,-5,-5])
        def choose(law):
            k = max(range(3),key=lambda i:dot(items[i],law))
            return items[k],bytes([k])
        b,law,proof,steps = certificate(3,choose)
        self.assertEqual(b,F(2,3))
        self.assertEqual(len(proof),2)
        self.assertEqual(law,[F(2,3),F(1,6),F(1,6)])
        encoded,weights = bundle(proof)
        self.assertEqual(weights,[1,1])
        self.assertNotEqual(select(encoded,0),select(encoded,1))
        with self.assertRaises(ValueError):
            select(encoded,2)
        for row in items:
            self.assertLess(min(dot(row,p) for p in ([F(7,10),F(3,10),0],[F(7,10),0,F(3,10)])),0)

    def test_observation(self):
        x = example()
        result = robust(x,5,0,0,0,0,False)
        self.assertEqual(result["bound"],F(5,6))
        self.assertEqual(result["shared"],F(5,2))
        self.assertEqual(result["probes"]["middle"]["local"],F(5,4))
        self.assertEqual(result,robust(x,5,0,0,0,0,True))
        self.assertEqual(robust(x,10,0,0,0,0,False)["bound"],1)
        self.assertEqual(fixed(x[0][1],1),15)

    def test_unknown(self):
        x = example()
        gains,table,walks = answer(x,[1,0])
        self.assertEqual(step(table,0,("bridge",0)),-1)
        self.assertEqual(step(table,0,("bridge",1)),0)
        for signal in (None,b"\3",b"",b"\1\0"):
            off = advance(table,0,signal)
            self.assertIsNone(off)
            self.assertEqual(step(table,off,("poll",0,2)),0)

    def test_cost(self):
        self.assertEqual(sufficient(F(5,2),3),7)
        self.assertEqual(sufficient(1,-3),1)
        self.assertIsNone(sufficient(0,2))
