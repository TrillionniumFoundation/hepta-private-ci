import unittest

from . import verify as v


class Check(unittest.TestCase):
    def test_overlap(self):
        masks=[{0,1},{1,2},{0,2}]
        self.assertGreater(v.prove(masks,2),1)
        self.assertRaises(ArithmeticError,v.prove,masks,3)

    def test_reject(self):
        a=(1,1)+(0,)*83
        b=(-1,1)+(0,)*83
        rows=[(a,0),(b,1)]
        cuts=[[[1],[[0,1],[1,1]]]]
        self.assertEqual(v.verify_cuts(rows,cuts)[1],2)
        self.assertRaises(ArithmeticError,v.verify_cuts,[(a,0),(b,0)],cuts)
        self.assertRaises(ArithmeticError,v.verify_cuts,rows,[[[0],[[0,1],[1,1]]]])
