import itertools
import struct
import unittest
from fractions import Fraction
from .owner_integer import State,Row,dyadic,bits,S,dot


class Arithmetic(unittest.TestCase):
    def test_round(self):
        self.assertEqual(bits(0,1),0)
        self.assertEqual(bits(1,1<<150),0)
        self.assertEqual(bits(-1,1<<150),0x80000000)
        self.assertEqual(bits(3,1<<150),2)
        self.assertEqual(bits((1<<24)-1,1<<150),1<<23)
        self.assertEqual(bits((1<<25)-1,1<<24),0x40000000)
        self.assertEqual(bits((1<<24)+1,1<<24),0x3f800000)
        self.assertEqual(bits((1<<24)+3,1<<24),0x3f800002)
        self.assertEqual(bits(((1<<24)-1)<<104,1),0x7f7fffff)
        self.assertRaises(ValueError,bits,((1<<25)-1)<<103,1)
        self.assertRaises(ValueError,bits,1,0)
        for i in range(-64,64):
            for n in (1,3,5,100):
                self.assertEqual(struct.pack("<I",bits(i,n)),struct.pack("<f",i/n))

    def setUp(self):
        self.rows = tuple(Row(i,str(i),tuple(dyadic(v) for v in r),(4,4*(-1)**i))
                          for i,r in enumerate(((1,.5,0,.5),(.25,1,0,0),(0,.25,1,0),(.5,1,.5,1))))

    def test_independent(self):
        for n in range(1,5):
            for rows in itertools.combinations(self.rows,n):
                s = State.clean(rows)
                for i,r in enumerate(rows):
                    self.assertEqual([Fraction(dot(w,r.x),s.det) for w in s.w],list(r.y))
                    self.assertEqual([Fraction(dot(z,r.x),s.det) for z in s.dual],
                                     [int(i==j) for j in range(n)])
                    t = s.remove(i)
                    changed = r._replace(source="correction",y=(-4,-4))
                    self.assertEqual(s.correct(i,changed),State.clean(rows[:i]+(changed,)+rows[i+1:]))
                    if n==1:
                        self.assertIsNone(t)
                    else:
                        self.assertEqual(t,State.clean(rows[:i]+rows[i+1:]))
                        self.assertEqual(t.add(r),s)
                        self.assertEqual(t.add(changed),s.correct(i,changed))

    def test_invalid(self):
        for v in (float('inf'),float('-inf'),float('nan'),1.1,2**-50,True):
            self.assertRaises(ValueError,dyadic,v)
        a,b = self.rows[:2]
        s = State.clean((a,b))
        for row in (b._replace(x=a.x),b._replace(source=a.source),b._replace(x=b.x[:-1]),
                    b._replace(y=()),b._replace(key=0),b._replace(y=(True,4))):
            self.assertRaises(ValueError,State.clean,(a,row))
            self.assertRaises(ValueError,s.remove(1).add,row)
        for row in (a,b,b._replace(source="new"),a._replace(source=b.source),
                    a._replace(source="new",x=b.x)):
            self.assertRaises(ValueError,s.correct,0,row)
        self.assertRaises(ValueError,s.remove,-1)
        self.assertRaises(ValueError,s.remove,True)
        self.assertRaises(ValueError,State.clean,())
