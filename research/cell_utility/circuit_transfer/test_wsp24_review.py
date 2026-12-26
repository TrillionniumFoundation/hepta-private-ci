from fractions import Fraction as Q
from struct import pack,unpack
import unittest
from wsp24_review import sensitivity,distance,readpoint


def word(x):
    return unpack(">Q",pack(">d",x))[0]


def pair(x):
    return dict(numerator=str(x.numerator),denominator=str(x.denominator))


class Wsp(unittest.TestCase):
    def test_machine_words(self):
        old = [word(1),word(3),word(-2)]
        new = [word(0.5),word(2.5),word(-2.5)]
        row = dict(new_bias3_words=new,distance_squared=pair(Q(3,4)))
        self.assertEqual(distance(old,row,word(0.5)),Q(3,4))
        new[0] += 1
        with self.assertRaises(ValueError):
            distance(old,row,word(0.5))

    def test_weights(self):
        zero = (Q(),)*4
        d = sensitivity(zero,(Q(-3,200),Q(-1,25),Q(-1),Q(1,200)))
        self.assertEqual(d["minimum_call_price_at_quarter"],Q(1,200))
        self.assertEqual(d["minimum_risk_weight_at_cent"],Q(1,8))
        self.assertEqual(d["common_discount_at_zero"],Q(1,4))

    def test_identity(self):
        s = dict(mean=pair(0),risk=pair(1),calls=pair(1),J=pair(Q(-26,100)))
        self.assertEqual(readpoint(s)[-1],Q(-13,50))
        with self.assertRaises(ValueError):
            readpoint(dict(s,J=pair(0)))
