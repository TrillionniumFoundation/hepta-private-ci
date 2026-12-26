from unittest import TestCase
from . import audit as a


class Integer(TestCase):
    def test_maximum(self):
        for sign in (-1,1):
            row=dict(changed=6144,total=sign*a.B*6144,square=6144*a.B**2,
                     up=6144*int(sign>0),down=6144*int(sign<0),unchanged=0)
            record=a.reconcile([row]*256)
            evidence=a.bounds(record["total"],record["square"],record["count"])
            self.assertEqual((record["low"],record["high"]),(evidence["low"],evidence["high"]))
            self.assertGreater(record["square"],1<<64)

    def test_empty(self):
        row=dict(changed=0,total=0,square=0,up=0,down=0,unchanged=6144)
        record=a.reconcile([row]*256)
        self.assertLess(record["low"],0)
        self.assertEqual(record["low"],-record["high"])
        with self.assertRaises(ArithmeticError):
            a.reconcile([row]*255+[dict(row,square=1)])
