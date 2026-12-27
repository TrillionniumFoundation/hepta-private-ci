import unittest
from fractions import Fraction as F
from .report import read


class Test(unittest.TestCase):
    def test_counts(self):
        for d,domain in read().items():
            for rule,methods in domain.items():
                for key,item in methods.items():
                    old = item["baseline"]
                    for mode,v in item["cost"].items():
                        self.assertEqual(v["dispatch"],old["calls"])
                        self.assertEqual(v["writes"],old["writes"])
                        self.assertEqual(v["replies"],old["calls"])
                        self.assertLessEqual(v.get("state_queries",0),old["query"])
                        self.assertEqual(v["rounds"],v["dispatch"]+v.get("length_rounds",0)+v.get("state_rounds",0))
                        self.assertLessEqual(v["win"]+v["loss"],item["groups"])

    def test_rates(self):
        for d,domain in read().items():
            for rule,methods in domain.items():
                for key,item in methods.items():
                    for mode,v in item["cost"].items():
                        self.assertEqual(item["baseline"]["exact_bytes"],v["saved"]+v["bytes"])
                        self.assertEqual(v["bytes"],5*v["dispatch"]+v.get("length_queries",0)+v.get("length_bytes",0)
                                         +v.get("state_queries",0)+v.get("delta",0))
                        for cycles,rate in v["runs"].items():
                            self.assertEqual(F(rate),v["bytes"]+F(item["table"],int(cycles)))
