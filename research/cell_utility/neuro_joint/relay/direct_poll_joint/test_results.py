from fractions import Fraction as F
from math import factorial
import unittest
from .report import read,root,HERE,json,at
from .coupling import first_positive,PRICE


class Check(unittest.TestCase):
    def test_extremes(self):
        report = read()
        previous = json.loads((HERE/"../direct_poll_shift/results.json").read_bytes())
        self.assertEqual(report["prior"],root(previous))
        self.assertEqual(len(report["panels"]),6)
        for name,item in report["panels"].items():
            self.assertEqual(len(item),4)
            for d,row in item.items():
                frequencies = row["frequency"]
                self.assertEqual(sum(frequencies.values()),5)
                self.assertEqual(sum(row["histogram"].values()),120)
                self.assertEqual(max(map(F,row["histogram"])),F(row["vertex_max"]))
                self.assertGreaterEqual(F(row["vertex_min"]),0)
                n = 120
                for k in frequencies.values():
                    n //= factorial(k)
                self.assertEqual(row["distinct"],n)
                earlier = previous["panels"][name]["grid"]["delays"][d]
                self.assertEqual(row["shared"]["fees"]["live1"]["best"],
                                 earlier["return"]["fee"]["live1"]["values"][-1])

    def test_envelope(self):
        report = read()
        for item in report["panels"].values():
            for row in item.values():
                values = {}
                points = {F(v) for v in report["probes"]}
                for key in ("shared","best_direction","all"):
                    v = row[key]
                    lines = values[key] = [tuple(map(F,line)) for line in v["lines"]]
                    self.assertEqual(at(lines,0),0)
                    if key!="shared":
                        self.assertEqual(at(lines,1),F(row["vertex_max"]))
                    for x,y in v["vertices"]:
                        self.assertEqual(at(lines,F(x)),F(y))
                        points.add(F(x))
                    for tag,fees in v["fees"].items():
                        cost = PRICE*int(tag[-1])-(F(row["source_change"]) if tag.startswith("start") else 0)
                        q = first_positive(lines,cost)
                        self.assertEqual(F(fees["worst"]),-cost)
                        self.assertEqual(F(fees["best"]),at(lines,1)-cost)
                        self.assertEqual(fees["threshold"],str(q) if q is not None else None)
                for p in points:
                    for key in ("shared","best_direction"):
                        self.assertLessEqual(at(values[key],p),at(values["all"],p))
