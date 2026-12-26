from fractions import Fraction as Q
from unittest import TestCase
from . import moments as m


def measure(j):
    dist=[0]*(2*m.R+1)
    dist[m.R+j]=m.S
    return dist


class Break(TestCase):
    def test_mixed_gate(self):
        rows=[[int(i==m.R+j)*m.T for i in range(2*m.R+1)] for j in (2,-3)]
        tails=m.a.read(rows)
        rule=[m.a.WINDOW,0,-5,5]
        for first in (0,1):
            for second in (0,1):
                _,ask,win=m.verification(rows[first],tails[first],tails[second],rule)
                self.assertEqual(ask[1],m.G)
                self.assertLessEqual(win[0],int(first+second==0)*m.G)
                self.assertGreaterEqual(win[1],int(first+second==0)*m.G)

    def test_kernels(self):
        for c in (1,4,11):
            for old,new in ((-1,1),(1,-1),(-1,-3),(0,0)):
                x=m.survival(measure(old),c,False)
                y=m.survival(measure(new),c,True)
                for point in range(32):
                    for n in range(32):
                        used=min(point,n)
                        lo,hi=m.transition(x,y,n,used)
                        peak=max(0,-used*old)
                        live=peak<c and peak-(n-used)*new<c
                        self.assertLessEqual(lo,m.G*live)
                        self.assertGreaterEqual(hi,m.G*live)

    def test_issued_before_switch(self):
        start=[m.ZERO,m.ZERO,[m.G,m.G]]
        def pay(n,used):
            return [m.G*int(used==0)]*2
        # The first commitment is made before slot three. It must be paid
        # at slot four even after a negative report on slot three.
        for t in range(33):
            before,after=m.recovery_credit(start,t,pay)
            if t<=2:
                self.assertEqual(before,m.ZERO)
                self.assertEqual(after,[29*m.G]*2)
            elif t==3:
                self.assertEqual(before,m.ZERO)
                self.assertEqual(after,[m.G]*2)
            else:
                self.assertEqual(before,[m.G]*2)
                self.assertEqual(after,m.ZERO)

    def test_random_walk(self):
        row=measure(-1)
        row[m.R-1]=row[m.R]=m.S//2
        for cap in (1,3,7):
            from math import comb
            x=m.survival(row,cap,False)
            y=m.survival(row,cap,True)
            for n in range(32):
                truth=Q(sum(comb(n,k) for k in range(min(cap,n+1))),2**n)*m.G
                for first in range(n+1):
                    low,high=m.transition(x,y,n,first)
                    self.assertLessEqual(low,truth)
                    self.assertGreaterEqual(high,truth)
