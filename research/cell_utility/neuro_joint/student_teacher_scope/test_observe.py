from unittest import TestCase
from . import observe as e


class Representations(TestCase):
    def test_dimension(self):
        self.assertEqual(e.position("Y",None,7,535),2140)
        self.assertEqual(e.position("TY",None,7,535),14986)
        self.assertEqual(e.position("TY",2),14987)
        self.assertEqual(e.position("Y",7),2146)
        with self.assertRaises(ArithmeticError):
            e.position("Y",1)

    def test_padding(self):
        for key,n in e.SIZES.items():
            needed=(n+7)//8
            e.validate(key,bytes(needed))
            with self.assertRaises(ArithmeticError):
                e.validate(key,bytes(needed-1))
            bad=(1<<n).to_bytes(needed,"little")
            with self.assertRaises(ArithmeticError):
                e.validate(key,bad)

    def test_address(self):
        self.assertEqual(e.receipt("Y")["reads"],24*2147)
        self.assertEqual(e.receipt("TY")["reads"],28*14993)
