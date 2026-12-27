import unittest
from .report import read,root,HERE,json,F
from .audit import PRICE,RISKS,split_check


class Check(unittest.TestCase):
    def test_inputs(self):
        old = json.loads((HERE/"../direct_poll_probe/results.json").read_bytes())
        v = read()
        self.assertEqual(v["prior"],root(old))
        self.assertEqual(v["validation"],split_check())
        for key in ("log","bill"):
            item = v[key]
            self.assertEqual(item["ties"],0)
            self.assertEqual(item["classified"],25)
            self.assertEqual({k for k,m,g in item["matches"]},{f"fixed/{i}" for i in range(9,37)}|{"local"})

    def test_payments(self):
        v = read()
        for key in ("log","bill"):
            details = v[key]["details"]
            for risk,steps in zip(RISKS,details["schedules"],strict=True):
                n = steps["n"]
                self.assertLessEqual(F(details["passing"])**n,risk)
                self.assertGreater(F(details["passing"])**(n-1),risk)
                self.assertEqual(steps["reserve"],PRICE*n*details["maximum"])
                for label,fees in steps["invoices"].items():
                    rate = F(fees["pass_chance"])
                    closed = sum(rate**k for k in range(n))
                    self.assertEqual(F(fees["mean_calls"]),closed)
                    self.assertEqual(F(fees["sequential"]),closed*F(fees["mean"]))
                    self.assertLessEqual(F(fees["sequential"]),F(fees["fixed"]))
                    self.assertLessEqual(F(fees["fixed"]),steps["reserve"])
