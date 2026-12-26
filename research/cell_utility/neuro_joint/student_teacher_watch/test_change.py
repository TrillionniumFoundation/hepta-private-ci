from fractions import Fraction as Q
from unittest import TestCase

from . import change as x

S=x.S


class Switch(TestCase):
    def test_forced(self):
        n=32
        trace=([0,S]+[0]*15,[0]*17,0)
        up=[0,0,S]
        down=up[::-1]
        for width in (1,3,9):
            first=dict(forward=x.prefix(up,trace[0],n,width))
            next_=dict(backward=x.suffix(down,n,width))
            for cut in range(n+1):
                outcome=x.segment(first,next_,n,cut,trace,width,0,0)
                length=max(0,cut-1)+min(width,n-max(cut,1))
                self.assertEqual(outcome["active"][0],length)
                self.assertEqual(outcome["before"][0],max(0,cut-1))
                self.assertEqual(outcome["pilot"][0],1)

    def test_mixture(self):
        # A surviving zero score gets a fair chance to stop at each position.
        row=[S//2,S//2,0]
        trace=([0,S//2,S//2]+[0]*14,[0]*17,0)
        m=dict(forward=x.prefix(row,trace[0],32,1),backward=x.suffix(row,32,1))
        expected=sum((Q(1)-Q(1,2**n)) for n in (30,31))
        for cut in range(33):
            result=x.segment(m,m,32,cut,trace,1,0,0)
            self.assertEqual(result["active"][0],expected)
            self.assertEqual(result["pilot"][0],Q(3,2))
