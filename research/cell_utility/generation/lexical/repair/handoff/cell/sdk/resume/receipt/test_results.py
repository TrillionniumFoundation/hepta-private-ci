"""Verify all positions are counted even when strict recovery declines to resume."""
import json
from pathlib import Path
import unittest


class Boundaries(unittest.TestCase):
    def test_totals(self):
        here = Path(__file__).resolve().parent
        results = json.loads((here/"results.json").read_text())["panels"]
        reference = json.loads((here.parent/"results.json").read_text())["baseline"]
        for name, p in results.items():
            n = reference[name]["writes"]
            self.assertEqual(p["unknown"]["pairs"], n)
            self.assertEqual(p["unknown"]["denied"], 2*n)
            self.assertEqual(p["unknown"]["audit_questions"], 12*n)
            self.assertEqual(p["actual"]["stored_prefix_operations"], n)
            self.assertEqual(p["pipe"]["processes"], n)
            self.assertEqual(p["sdk"]["runs"], 4*p["sdk"]["categories"])
            self.assertEqual(p["sdk"]["approved"], p["sdk"]["interruptions"])
            methods = p["methods"]
            self.assertEqual(sum(m["recovery_approvals"] for m in methods.values()),
                             p["actual"]["direct_recovery_approvals"])
            self.assertEqual(sum(m["recovery_writes"] for m in methods.values()),
                             p["actual"]["direct_recovery_writes"])
            for m in methods.values():
                self.assertEqual(m["accepted"]+m["no_consensus"]+m["conflict"], n)
                self.assertEqual(m["checks"], m["accepted"])
                self.assertEqual(m["repeated"], 0)
                self.assertEqual(m["recovery_approvals"], n+m["checks"]+m["recovery_writes"])
                self.assertEqual(m["calls"], 12*n+m["prefix_writes"]+m["recovery_writes"]+m["checks"])
            for policy in ("strict", "receipt"):
                before, after = methods["proposed_"+policy], methods["confirmed_"+policy]
                self.assertEqual(before["prefix_writes"]+n, after["prefix_writes"])
                self.assertEqual(p["unknown"]["calls_including_issuance"],
                                 2*(6*n+after["prefix_writes"]))
