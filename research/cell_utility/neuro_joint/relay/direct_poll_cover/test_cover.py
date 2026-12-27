from fractions import Fraction as F
import unittest
from .audit import cover,early,split_check,sample_bound


def row(j,c,v):
    return (("poll",j,1),[(0,c,0,j)],v)


def last(j,c):
    return (("assign",j,2),[(0,c,0,j),(1,c,0,j+1)],None)


class Test(unittest.TestCase):
    def test_incomplete(self):
        v = {i:(bool(i),[last(0,4)]) for i in range(2)}
        for bill in (True,False):
            self.assertEqual(cover(v,bill)[1],[(0,1)])
        v[1] = True,[last(0,5)]
        self.assertEqual(cover(v,False)[1],[(0,1)])
        self.assertEqual(cover(v,True)[1],[])

    def test_early(self):
        v = {0:(True,[row(0,0,b"a"),row(1,2,b"x"),last(2,6)]),
             1:(True,[row(0,0,b"b"),row(1,2,b"x"),last(2,6)]),
             2:(False,[row(0,0,b"b"),row(1,2,b"y"),last(2,6)])}
        report = cover(v,False)
        self.assertEqual(report,cover(v,True,True))
        rows,errors,stats = report
        self.assertFalse(errors)
        self.assertEqual([rows[i][4] for i in range(3)],[1,2,2])
        self.assertLess(sum(a[0] for a in rows.values()),3*7)

    def test_cost(self):
        self.assertEqual(split_check()["splits"],sum(range(2,70)))
        with self.assertRaises(ValueError):
            cover({0:(True,[row(0,5,b"x"),last(1,1)])},True)

    def test_geometric(self):
        self.assertEqual(early(3,F(1,2),4),(F(7,4),7))
        self.assertEqual(early(11,F(1),4),(11,44))
        self.assertEqual(early(8,F(0),4),(1,4))

    def test_lower(self):
        self.assertEqual(sample_bound(F(741,755),F(1,20)),161)
        self.assertEqual(sample_bound(F(741,755),F(1,100)),247)
