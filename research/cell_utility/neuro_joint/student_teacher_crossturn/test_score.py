from fractions import Fraction as F
from unittest import TestCase

from . import score as s


class Pairs(TestCase):
    def test_ties(self):
        p = (F(1,3),)*3
        self.assertEqual(s.scored([p],1),(F(2,3),0,(1,0,0)))
        self.assertEqual(s.scored([s.cell.rule(0)],0),(F(1,6),1,(1,0,0)))

    def test_matching(self):
        p,q,r = map(s.cell.rule,range(3))
        self.assertEqual(s.changed([p,q,r],[p],2),(F(2,3),F(1,3),0))
        self.assertEqual(s.changed([p,q,r],[p]*3+[q]*3+[r]*3,0),(0,0,0))
        self.assertEqual(s.changed([p,p,p],[r],2),(1,0,1))

    def test_outlier(self):
        x = s.contrast([F(1,8),F(1,8),F(1,4)],[F(1,8),F(1),F(1,8)])
        self.assertTrue(x["improvement"]>0 and x["leave_one_min"]<0)
        self.assertEqual((x["wins"],x["ties"],x["losses"]),(1,1,1))
