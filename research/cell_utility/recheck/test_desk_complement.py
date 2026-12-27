from itertools import permutations
import unittest
from .desk_complement import Incomplete,complement


class Closed(unittest.TestCase):
    def test_last_five(self):
        known = [range(i,i+5) for i in range(0,55,5)]
        self.assertEqual(complement(known,range(60),True),tuple(range(55,60)))
        self.assertEqual(complement(known,range(60),False),())
        self.assertEqual(complement(known,range(61),True),())
        self.assertEqual(complement(known[:-1],range(60),True),())
        with self.assertRaises(ValueError):
            complement(known+known,range(60),True)

    def test_inference_is_local(self):
        n = Incomplete([[int(a==i%5) for a in range(5)] for i in range(60)],"fill")
        for j in range(0,55,5):
            for p in permutations(range(j,j+5),2):
                n.learn(p,False)
        self.assertEqual(n.decide(0,56,57),(1,tuple(range(55,60))))
        self.assertEqual(n.pop(),{(56,57)})
        self.assertEqual(n.fill_use,1)
        self.assertEqual(n.sym.group(56),())

    def test_partial(self):
        n = Incomplete([[1]*5 for _ in range(60)],"part")
        for p in permutations(range(3),2):
            n.learn(p,False)
        self.assertEqual(n.decide(1,0,2),(2,()))
        self.assertEqual(n.partial_use,1)
