from fractions import Fraction as F
import unittest
from .report import read,root,HERE,json


class Check(unittest.TestCase):
    def test_partitions(self):
        report = read()
        self.assertEqual(report["prior"],root(json.loads((HERE/"../direct_poll_slot/results.json").read_bytes())))
        self.assertEqual(report["slot"],9)
        panels = report["panels"]
        self.assertEqual(len(panels),6)
        for name in ("original","first","second"):
            groups = [panels[f"{name}/{p}"] for p in ("old","weak")]
            self.assertEqual(groups[0]["keys"],groups[1]["keys"])
            for group in groups:
                self.assertEqual(group["sizes"],[8,8 if name=="second" else 9])
                self.assertEqual(group["independent"]["cases"],25)
                self.assertEqual(group["independent"]["equalities"],8)
                self.assertEqual(group["independent"]["hull"],[[5*x,5*y] for x,y in group["grid"]["local"]])

    def test_invoices(self):
        report = read()
        for panel in report["panels"].values():
            for mode in ("grid","continuous"):
                x = panel[mode]
                for row in x["delays"].values():
                    for field in ("return","poll"):
                        t = row[field]
                        if row["ceiling"] is not None:
                            self.assertLessEqual(F(t["ceiling"]),F(row["ceiling"]))
                        price = t["fee"]
                        for i,v in enumerate(report["prices"]):
                            gain = lambda k:F(price[k]["values"][i])
                            self.assertEqual(gain("live1")-gain("live7"),6*F(v))
                            self.assertEqual(gain("start1")-gain("live1"),
                                F(x["source_gain"])-F(x["source_cost"])*F(v))
