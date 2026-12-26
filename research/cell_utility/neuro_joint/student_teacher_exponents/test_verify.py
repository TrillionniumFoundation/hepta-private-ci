from unittest import TestCase
from . import verify as v


class Verify(TestCase):
    def test_prices(self):
        self.assertLess(v.Q(v.paid(1590)["total"]),v.Q(v.paid(1625)["total"]))
        self.assertEqual(v.Q(v.paid(1625)["total"]),v.Q("192734158943/917504000000"))

    def test_threshold(self):
        record=v.read("certificate")["optimum"]
        caps=[]
        for rate,row in zip(v.RATES,record["upper"],strict=True):
            a,b=map(int,row)
            caps.append(dict(cap=v.Q((100-rate)*a+rate*b,100*v.D)))
        for row in record["result"]:
            n,c,d=[row[k] for k in ("n","c","d")]
            self.assertEqual(v.point(n,c,d,caps,[1,1]),row)
            with self.assertRaises(ValueError):
                v.point(n,c-1,d,caps,[1,1])
