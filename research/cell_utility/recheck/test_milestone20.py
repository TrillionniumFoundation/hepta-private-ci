import math
from struct import pack
import unittest
from .milestone20 import distance,limbs,F


class AuditTests(unittest.TestCase):
    def test_three_separate_words(self):
        def check(*x):
            return distance(pack("<7d",*x),[56,3168,8])
        self.assertEqual(check(3,0,4,0,1,1,5),(0,1,limbs(F(25))+limbs(F(2))+limbs(F(25))))
        self.assertEqual(check(3,0,4,0,1,1,math.nextafter(5.,0.))[:2],(0,0))
        self.assertEqual(check(-0.,0,0,0,0,0,-0.)[0],4)
        self.assertEqual(check(0,math.inf,0,0,0,0,-0.)[0],1)
        self.assertEqual(distance(b"",[0,3168,8])[0],3)

    def test_exact_range(self):
        delta = math.ulp(0.)
        body = pack("<7d",0,delta,0,delta,0,0,delta)
        status,ok,work = distance(body,[56,3168,8])
        self.assertEqual((status,ok,work[0]),(0,0,2))
        x = math.nextafter(math.inf,0.)
        self.assertEqual(distance(pack("<7d",*([x,-x]*3+[x])),[56,3168,8])[:2],(0,0))
