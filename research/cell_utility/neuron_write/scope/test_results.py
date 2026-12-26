from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from unittest import TestCase
import json


HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def qualify(rows):
    m,b = rows["main"],rows["adam"]
    p = all(m[k]["hits"]>=b[k]["hits"] and 100*m[k]["hits"]>=n*m[k]["count"]
            for k,n in (("registered",95),("rewrite",75)))
    g = all(100*m[k]["kept"]>=95*m[k]["count"] and m[k]["kept"]>=b[k]["kept"]
            and 200*m[k]["sum_kl"]<=m[k]["count"] for k in ("near","similar","random"))
    return dict(complete=p and g,positive=p,protected=g)


class PublicScopes(TestCase):
    def setUp(self):
        self.lock = read("sealed.json")
        self.report = read("results.json")
        self.rows = self.report["raw"]

    def test_files(self):
        for p,v in self.lock["sources"].items():
            self.assertEqual(sha256((HERE/p).read_bytes()).hexdigest(),v)
        self.assertEqual(sha256((HERE/"sealed.json").read_bytes()).hexdigest(),self.report["seal"])
        self.assertEqual((HERE/"seed.txt").read_text().strip(),self.lock["seed"])
        self.assertEqual(self.lock["examples_seen"],0)
        self.assertEqual(self.lock["backwards"],dict(main=0,adam=32))
        self.assertTrue(self.report["restored"])
        self.assertEqual(self.report["adoptions"],0)

    def test_rebuild(self):
        self.assertEqual(len(self.lock["banks"]),8)
        self.assertEqual(len(self.report["blocks"]),8)
        for bank in self.lock["banks"]:
            self.assertEqual(len(bank["bounds"]),32)
            for item in bank["bounds"]:
                self.assertTrue(item["qualified"])
                self.assertGreaterEqual(Fraction(item["bound"]),Fraction(1,2))
        self.assertEqual(self.report["checked"],3840)
        for block in self.report["blocks"]:
            self.assertEqual(block["checked"],480)
            self.assertLess(block["drift"],.00002)
            self.assertEqual(block["complete"],qualify(block["raw"])["complete"])
        for name,row in self.rows.items():
            for k,total in row.items():
                rebuilt = Counter()
                for block in self.report["blocks"]:
                    rebuilt.update(block["raw"][name][k])
                self.assertEqual(dict(rebuilt),total)
            self.assertEqual(sum(a["count"] for a in row.values()),3840)

    def test_locality(self):
        self.assertEqual(sum(a["complete"] for a in self.report["blocks"]),5)
        self.assertEqual(self.report["overlap"],dict(near=1,random=0,similar=0))
        self.assertEqual(qualify(self.rows),dict(positive=True,protected=False,complete=False))
        self.assertFalse(self.report["complete"])
        for name in ("main","adam","lookup","certified"):
            a = self.rows[name]
            self.assertEqual(a["registered"]["hits"],256)
            self.assertEqual(a["rewrite"]["hits"],420)
            self.assertEqual(a["near"]["active"],2)
            self.assertEqual(a["near"]["kept"],2558)
            self.assertEqual(a["random"]["active"]+a["similar"]["active"],0)
        self.assertGreater(self.rows["main"]["near"]["sum_kl"]/2560,.005)
        self.assertLess(self.rows["lookup"]["near"]["sum_kl"]/2560,.005)
        self.assertEqual(self.rows["member"]["rewrite"]["hits"],511)
        self.assertEqual(self.rows["overlap"]["similar"]["active"],14)

    def test_clocks(self):
        for item in (read("fit_time.json"),read("timing.json")["rebuild"]):
            self.assertEqual(len(item["banks"]),8)
            for bank in item["banks"]:
                self.assertTrue(all(v["cpu_ms"]>0 for v in bank.values()))
                self.assertGreater(bank["total"]["cpu_ms"],sum(v["cpu_ms"] for k,v in bank.items() if k!="total"))
