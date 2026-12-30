"""Model-independent spatial oracle and permutation and translation checks."""
import unittest
from itertools import permutations
from relation import relative, EDGE


class Relations(unittest.TestCase):
    def test_equivariant(self):
        for ax,ay in ((40,100),(100,140)):
            for d,(dx,dy) in EDGE.items():
                def obj(forward,side=0):
                    return {'xy':[ax+dx*forward-dy*side,ay+dy*forward+dx*side]}
                correct=obj(23)
                points=[obj(-6),obj(40),correct,obj(2,2)]
                for ns in permutations(points):
                    for strict in (False,True):
                        self.assertEqual(relative(ns,(ax,ay),d,strict),correct)
                self.assertIsNone(relative([obj(1,5),obj(1,-5)],(ax,ay),d))
                self.assertIsNone(relative([obj(0),obj(-1)],(ax,ay),d))
                self.assertIsNone(relative([obj(1,1)],(ax,ay),d,True))
                self.assertEqual(relative([obj(1,1)],(ax,ay),d),obj(1,1))

    def test_no_guess(self):
        self.assertIsNone(relative([], (20,80), 'north'))
        self.assertIsNone(relative([dict(xy=[-1,200])], (20,80), 'north'))


if __name__=='__main__':
    unittest.main()
