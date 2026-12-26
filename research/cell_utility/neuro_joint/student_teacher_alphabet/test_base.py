from itertools import product
from unittest import TestCase

from . import base as a


class Quantize(TestCase):
    def test_all(self):
        for terms in product(range(4),repeat=5):
            if sum(terms):
                values,error = a.quantize(terms,sum(terms),scale=11)
                self.assertEqual(sum(values),11)
                self.assertTrue(all(bool(v)==bool(w) for v,w in zip(values,terms,strict=True)))
                self.assertTrue(error<=a.Q(15,22))

    def test_coarsening(self):
        law = [[a.SIZE//32]*32+[0]]*96
        grouped = a.letters(law,(1,6,8))[0]
        self.assertEqual(a.letters(law,(6,))[0],[sum(grouped[:2]),sum(grouped[2:])])
        self.assertRaises(ArithmeticError,a.letters,law,(6,6))
        self.assertRaises(ArithmeticError,a.letters,law,(7,6))
