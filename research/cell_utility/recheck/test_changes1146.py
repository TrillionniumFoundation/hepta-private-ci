import json
import unittest

from .changes1146 import HERE, growth, recovery, sequential


class Recount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((HERE/"changes1146.json").read_bytes())

    def test_contrasts(self):
        for kind, modes in self.report["growth"].items():
            for mode, row in modes.items():
                gains = row["gaps"]
                self.assertEqual(len(gains), 16)
                expected = (1025 if mode == "1" else 2298) if kind == "composable" else 0
                self.assertTrue(all(x>0 if expected else x==0 for x in gains))
                self.assertEqual(sum(gains), row["gain"])
                self.assertEqual(row["totals"][2]-row["totals"][1], expected)
                self.assertEqual(row["gain"], expected)
        self.assertTrue(self.report["recovery"]["2"]["contrasts"]["route_pass"])
        self.assertFalse(self.report["recovery"]["3"]["contrasts"]["route_pass"])
        self.assertEqual(sum(self.report["stopping"]["observations"]), 177328)
        self.assertEqual(self.report["stopping"]["eligible"], 0)
        paid = self.report["paid"]
        self.assertEqual(len(paid["gates"]), 16)
        self.assertTrue(all(g["total"] < 0 and not g["passed"] for g in paid["gates"].values()))
        self.assertEqual(paid["counts"], dict(n=316800, calls=536920, reference=633600))

    def test_reject_bad_coverage(self):
        with self.assertRaises(ValueError):
            growth({"order":["pair","compiled","table","kernel","bp"]})
        with self.assertRaises(ValueError):
            recovery([{}]*32, {})
        with self.assertRaises(ValueError):
            sequential({"runs":[[]]*96}, {})
