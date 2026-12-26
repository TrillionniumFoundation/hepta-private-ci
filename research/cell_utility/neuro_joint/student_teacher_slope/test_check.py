from fractions import Fraction as Q
from unittest import TestCase
from . import check as c

class Independent(TestCase):
    def test_ties(self):
        values,ids=[],[]
        c.update(values,ids,[1,2,1,4],5)
        c.update(values,ids,[1,3,0,3],8)
        c.update(values,ids,[0,4,0,4],9)
        self.assertEqual(values,[0,2,0,3])
        self.assertEqual(ids,[9,5,8,8])

    def test_dual(self):
        rows=[[0,0,3,4],[-1,2,5,6],[-2,4,7,8]]
        pair=[(0,0),(-1,3),(-2,4)]
        self.assertEqual(c.full(rows,Q(1,2),pair),(0,0,1))
        self.assertEqual(c.full(rows,Q(1),pair),(2,2,2))
        with self.assertRaises(ArithmeticError):
            c.full(rows,Q(1),[(0,0)])

    def test_ids(self):
        self.assertEqual(len(set(c.LABEL)),c.N)
        self.assertEqual(c.LABEL[2397],"T-1605@-8")
        self.assertEqual(c.LABEL[-1],"T535@7")
