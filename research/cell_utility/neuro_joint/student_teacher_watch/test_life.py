from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from . import life as l

S=l.S


def direct(row,c,n):
    r=len(row)//2
    out=[Q(0)]*n
    for path in product(range(-r,r+1),repeat=n-1):
        mass=Q(1)
        for x in path:
            mass*=Q(row[r+x],S)
        y=0
        out[0]+=mass
        for j,move in enumerate(path):
            y=max(0,y-move)
            if y>=c:
                break
            out[j+1]+=mass
    return out


class Monitor(TestCase):
    def test_repeat(self):
        for c in (1,2,3,7):
            row=[S//8,2*S//8,S//8,3*S//8,S//8]
            expected=direct(row,c,5)
            b,_,_=l.both(row,c,5)
            self.assertEqual(expected,[lo for lo,_ in l.survival(b,0)])
            self.assertTrue(all(x<=hi for x,(_,hi) in zip(expected,l.survival(b,0),strict=True)))
            back=l.survival(l.backward([v-1 for v in row],c,5),0)
            self.assertTrue(all(lo<=x<=hi for x,(lo,hi) in zip(expected,back,strict=True)))

    def test_extreme(self):
        for j in range(-3,4):
            row=[0]*7
            row[3+j]=S
            v,_,_=l.both(row,12,20)
            self.assertEqual([lo for lo,_ in l.survival(v,0)],
                             [lo for lo,_ in l.exact(20,20 if j>=0 else 12//-j)])

    def test_cost(self):
        yes=[0]*17
        no=[0]*17
        yes[1]=S//4
        no[4]=3*S//4
        for times in (1,2):
            a=l.exposure((yes,no,0),l.exact(63,8),64//times,times,0)
            self.assertEqual(a["declare"],(1-Q(3,4)**times,)*2)
            self.assertEqual(a["active"],(2*times,)*2)
            self.assertEqual(a["pilot"],(Q(13,4)*times,)*2)
            self.assertEqual(a["sent"],(Q(21,4)*times,)*2)
