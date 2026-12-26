from fractions import Fraction as Q
from unittest import TestCase
from . import mass as m


class Terminal(TestCase):
    def test_tail(self):
        policy=bytes([0,1,2])*8
        trial=m.branches(policy,1,1)
        later=m.branches(policy,7,1)
        self.assertEqual(list(trial),[0,0,0,1,2,2,2])
        self.assertEqual(list(later),[0,0,0,0,2,2,2])
        # The decline at -2 keeps its score unsigned index 1 and does not saturate to index 2.
        counts=[0,6,0,12,0,12,0]
        a,b,c=m.partition(trial,counts,6,1)
        self.assertEqual((a,b,c),([0,2,0],[0,1,0,0,0],2))
        a,b,c=m.partition(later,counts,6,1)
        self.assertEqual((a,b,c),([0,0,0],[0,1,0,2,0],2))

    def test_round(self):
        for n in range(1,18):
            for lost in range(n+1):
                for amount in (0,n-lost):
                    eps=Q(7,41)
                    low,high=m.quantize(amount,lost,n,eps)
                    self.assertEqual(low,max(0,((Q(amount,n)-eps)*m.G)//1))
                    self.assertEqual(high,min(m.G,-((-(Q(amount+lost,n)+eps)*m.G)//1)))

    def test_sequences(self):
        seq=m.prefixes()
        self.assertEqual(len(seq),8)
        self.assertEqual(len({row for rows in seq.values() for row in rows}),52)
        self.assertEqual(seq["sizes_to_hidden"][3],(3,3,3,0,0,0,0))
