from unittest import TestCase
from . import verify as a


class CrossCheck(TestCase):
    def test_dots(self):
        quarter=a.S//4
        rows=([quarter,2*quarter],[2*quarter,quarter])
        self.assertEqual(a.convolution(*rows),[quarter//2,5*quarter//4,quarter//2])

    def test_shared_draw(self):
        table=bytearray(a.W*17)
        table[a.K]=1
        table[a.W+a.K+1]=2
        row=[0]*(2*a.R+1)
        row[a.R+1]=a.v.DEN//4
        row[a.R]=3*a.v.DEN//4
        direct=a.repeated(table,{0,1},row,[a.NOW])
        stricter=a.repeated(table,{0,1},row,[2])
        verify=a.repeated(table,{0,1},row,[1])
        self.assertEqual(verify,direct)
        self.assertLess(stricter[1],direct[0])
        self.assertTrue(direct[0]<=a.G//4<=direct[1])

    def test_no_movement(self):
        row=[0]*(2*a.R+1)
        row[a.R]=a.S
        table=bytearray(a.W*17)
        table[a.K]=table[a.K+a.W]=1
        table[a.K+2*a.W]=2
        arrivals,fees=a.first_hits(table,row)
        self.assertEqual(arrivals[1][1],a.G)
        self.assertEqual(fees[1][1],2*a.G)
        self.assertEqual(a.lifetime(row)[63][1],63*a.G)

    def test_unreachable_open(self):
        row=[0]*(2*a.R+1)
        row[-1]=a.S
        table=bytearray(a.W*17)
        table[a.K]=1
        table[a.W-1]=table[2*a.W-1]=2
        cols=[a.v.columns(row,a.W,False)]
        seen,_=a.conditional(table,cols,{a.R},0,[[a.G,a.G]],a.r.MAIN)
        self.assertLessEqual(seen[0],a.G)
        self.assertEqual(seen[1],a.G)
