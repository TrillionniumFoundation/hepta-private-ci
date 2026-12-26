from unittest import TestCase

from . import witness as f


class Paths(TestCase):
    def test_unreachable(self):
        allowed=f.np.zeros((2,5),dtype=bool)
        allowed[0,0]=True
        allowed[1,2]=True
        self.assertEqual(f.prefix((2,0,1,0,0),allowed),(0,(0,2,0)))
        self.assertRaises(ArithmeticError,f.prefix,(1,0,1,1,0),allowed)

    def test_boundary(self):
        rules=[dict(steps=[2,4,6,8,-4],cutoff=[0]*480)]
        self.assertEqual(f.first(rules,0,[0,0]),0)
        self.assertEqual(f.first(rules,33,[0,0]),34)
        self.assertEqual(f.first(rules,33,[4,0,0]),0)
