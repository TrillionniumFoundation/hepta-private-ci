"""Tests make no requests for dialogue contents or model fitting."""
from fractions import Fraction as F
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import aggregate as study


class TestSummaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = study.frozen()
        path = study.HERE/"summary.json"
        cls.checksum = study.digest(path)
        cls.receipt = json.loads(path.read_bytes())
        cls.primary = cls.receipt["primary_sensitivity"]

    def test_receipt(self):
        report = self.receipt
        self.assertEqual(self.checksum,"5437949779d050392d5c934c9a16efee63c77858bdbe83d7070a005fc4f27f81")
        self.assertEqual(report["code"],study.digest(study.HERE/"aggregate.py"))
        self.assertEqual(report["pins"],study.PINS)
        self.assertEqual(report["primary"],study.PRIMARY)
        self.assertEqual(report["general_engine"],study.ENGINE)
        self.assertEqual(report["original_gates"],{k:self.source[k] for k in ("comparison","passed","quality")})
        for field in ("execution","reward","production","statistical_authorization"):
            self.assertIs(report[field],False)
        for field in ("actual_net","actual_cost","actual_causal_effect"):
            self.assertIsNone(report[field])

    def test_incomplete_class_bounds(self):
        for route,t in self.source["stats"].items():
            ledger = study.ledger(t,self.source["labels"])
            x = ledger["ambiguous_complete"]
            pairs = [(m,x-m) for m in range(t["wrong_method"]+1) if 0<=x-m<=t["wrong_keys"]]
            self.assertEqual(ledger["complete_method"],[pairs[0][0],pairs[-1][0]])
            self.assertEqual(ledger["complete_key"],[pairs[-1][1],pairs[0][1]])
            if route==study.PRIMARY:
                self.assertEqual(ledger,self.primary["ledger"])

    def test_error_cost_and_opportunity_cost(self):
        ledger = self.primary["ledger"]
        table = self.primary["all_complete"]
        C,W = ledger["exact"],ledger["complete_wrong"]
        for price in (0,F(1,4),1,4):
            self.assertEqual(list(map(F,table[str(price)]["relative"])),[C-price*W]*2)
        absolute = C-W-F(ledger["actual_calls_with_no_complete_option"],10)
        self.assertEqual(table["missed_service"]["absolute"],[str(absolute)]*2)
        self.assertEqual(table["missed_service"]["relative"],[str(absolute+F(ledger["calls"],10))]*2)
        bounds = [C-W-3*(ledger["complete_extra"]+n) for n in ledger["complete_method"][::-1]]
        charge = F(ledger["complete"],20)+F(ledger["opportunities"],100)
        self.assertEqual(table["severity"]["relative"],list(map(str,bounds)))
        self.assertEqual(table["severity_plus_charges"]["relative"],[str(n-charge) for n in bounds])

    def test_window(self):
        ledger = self.primary["ledger"]
        result = self.primary["diagnostic"]
        count = ledger["complete"]
        feasible = []
        for k in range(1,count+1):
            if 5*min(k,ledger["exact"])>=4*k and 10*min(k,ledger["nonempty_exact"])>=self.source["labels"]["nonempty"]:
                feasible.append(k)
            self.assertLess(5*max(0,k-ledger["complete_wrong"]),4*k)
        self.assertEqual([min(feasible),max(feasible)],result["possible"])
        self.assertIsNone(result["guaranteed"])

    def test_unknown_or_corrupt(self):
        t = self.source["stats"][study.PRIMARY]
        for bad in (dict(incomplete=t["incomplete"]+1),dict(complete_extra=t["extra"]+1),
                    dict(wrong_value=False),dict(nonempty=t["full"]+1)):
            self.assertRaises(ValueError,study.ledger,{**t,**bad},self.source["labels"])
        with TemporaryDirectory() as temp:
            fake = Path(temp)/"unrecognized.py"
            fake.write_text("raise AssertionError('must never run')")
            self.assertRaises(ValueError,study.engine,fake)
