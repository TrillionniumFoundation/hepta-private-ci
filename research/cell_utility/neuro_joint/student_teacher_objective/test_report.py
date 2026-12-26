"""Integrity, denominators, accounting and multiplicity in the aggregate replay."""
from hashlib import sha256
import json
from unittest import TestCase

from . import live as v


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock,cls.out = [json.loads((v.t.HERE/name).read_bytes()) for name in ("lock.json","results.json")]

    def test_manifest(self):
        for report in (self.lock,self.out):
            for k,want in report["files"].items():
                self.assertEqual(sha256((v.t.HERE/k).read_bytes()).hexdigest(),want,k)
        self.assertEqual(sum(a["lessons"] for a in self.lock["teachers"].values()),275)
        self.assertEqual(sum(a["reads"] for a in self.lock["teachers"].values()),722)

    def test_accounting(self):
        total = 0
        ok = sum(r["ok"] for r in self.out["cut"].values())
        self.assertEqual(set(self.out["results"]),{"1","2","3"})
        for budget,table in self.out["results"].items():
            self.assertEqual(set(v.ARMS),set(table))
            for arm,data in table.items():
                self.assertAlmostEqual(data["net"],data["correct"]-.02*data["reads"])
                counts = data["raw"]
                self.assertEqual(counts["trials"],396)
                self.assertEqual(counts["refused"],396-ok)
                self.assertLessEqual(counts["reads"],int(budget)*ok)
                self.assertEqual(sum(counts[k] for k in ("not_covered","omitted_after_read",
                                                        "surplus_only","correct")),ok)
                self.assertLessEqual(counts["at_cap"]+counts["early"],ok)
                if arm in v.a.TAGS:
                    self.assertEqual(counts["empty"],396-ok)
                total += counts["reads"]
        self.assertEqual(total,self.out["tool_calls"])
        self.assertTrue(self.out["unchanged"])

    def test_comparisons(self):
        table = self.out["results"]["3"]
        self.assertEqual(set(self.out["paired"]),set(v.PRIMARY))
        self.assertEqual(self.out["comparisons"],15)
        for k,test in self.out["paired"].items():
            self.assertAlmostEqual(test["diff"],table[v.a.MAIN]["net"]-table[k]["net"])
            self.assertLessEqual(test["wins"]+test["losses"],23)
            self.assertEqual(test["positive"],test["ci"][0]>0)
        self.assertEqual(self.out["all_pass"],all(vv["positive"] for vv in self.out["paired"].values()))
        self.assertEqual(len(self.out["panels"]),3)
        for i,name in enumerate(v.g.host.SOURCES):
            panel = self.out["panels"][name]
            self.assertAlmostEqual(panel["both"],table[f"mask_{7-(1<<i)}"]["by_source"][name]["net"])
            self.assertAlmostEqual(panel["both"]+panel["pooled_minus_leave"]["diff"],
                                   table[v.a.MAIN]["by_source"][name]["net"])
            self.assertEqual(len(panel["leave_minus_each"]),2)
