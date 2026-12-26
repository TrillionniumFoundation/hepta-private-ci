from unittest import TestCase

from . import verify as v


class Independent(TestCase):
    def test_no_contamination(self):
        yes=[v.G//2]*2
        gates=[[v.G]*2,yes,[0,0],yes]
        self.assertEqual(v.adverse(gates,0),yes)
        self.assertEqual(v.adverse(gates,v.v.D),[v.G]*2)
        self.assertEqual(v.combined(yes,yes),[v.G//4]*2)

    def test_duration(self):
        row=[0]*(4*v.K+1)
        row[0]=v.S
        self.assertTrue(v.duration([row,row],4,0,0)[0]<=1)
        self.assertEqual(v.duration([row,row],4,v.v.D,0)[1],63)
