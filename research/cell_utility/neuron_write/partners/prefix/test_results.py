"""Check raw, perturbed, workspace and canonical-suffix accounting."""
from collections import Counter
from pathlib import Path
import json
from unittest import TestCase

ROOT = Path(__file__).resolve().parent


class Diagnostic(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads((ROOT/"results.json").read_bytes())

    def test_accounting(self):
        self.assertTrue(self.r["hypothesis"] and all(self.r["checks"].values()))
        self.assertEqual(self.r["real_sessions"]+self.r["adoptions"]+self.r["network"],0)
        for name,v in self.r["views"].items():
            self.assertEqual(len(v["history"]),8)
            def counts(key):
                return sum((Counter(x[key]) for x in v["history"]),Counter())
            registered = counts("raw_registration")
            self.assertEqual([registered[k] for k in ("clause","prefix","member")],[3072,0,3072])
            self.assertEqual(counts("old")["near"],17368 if name=="natural" else 0)
            self.assertEqual(counts("old")["home"]+counts("old")["remote"],0)
            self.assertEqual(counts("conflict"),dict(distinct=6185,mixed=17,errors=17))
            category = counts("category")
            self.assertEqual(category["other_literal"]+category["other_complete"],64 if name=="natural" else 0)
            self.assertEqual(category["other_sentence"],0 if name=="natural" else 64)
            for method,row in v["rows"].items():
                totals = row["total"]
                self.assertEqual((totals["near"],totals["home"],totals["remote"]),(30720,3072,3072))
                self.assertEqual(totals["near_active"],totals["changed"])
                self.assertAlmostEqual(1-totals["changed"]/30720,row["top_retained"])
                self.assertAlmostEqual(totals["kl"]/30720,row["mean_kl"])
                self.assertEqual(row["pass"],method not in ("shift","missing"))

    def test_workspaces_and_prefix(self):
        for name,v in self.r["views"].items():
            rows = v["rows"]
            self.assertEqual(rows["member"],rows["space1"])
            self.assertEqual(rows["clause"]["total"]["remote_routed"],2926)
            self.assertEqual(rows["prefix"]["total"]["changed"],64 if name=="intro" else 0)
            self.assertEqual(rows["prefix"]["total"]["remote_routed"],3072)
            for n,changes in zip((1,2,4,8,16,48),(64,32,13,6,5,3),strict=True):
                row = rows["space"+str(n)]["total"]
                self.assertEqual((row["changed"],row["home_routed"],row["remote_routed"]),(changes,3072,3072))
            for negative,c in (("shift",9),("missing",0)):
                row = rows[negative]["total"]
                self.assertEqual((row["changed"],row["remote_routed"]),(c,0))
            by_suffix = [r["suffix"]["prefix"] for r in v["history"]]
            self.assertEqual(sum(x["near_active"] for x in by_suffix),64)
