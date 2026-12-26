"""Accounting identities from aggregate reports."""
import json
from pathlib import Path
import unittest


class Summary(unittest.TestCase):
    def test_predicted_savings(self):
        here = Path(__file__).resolve().parent
        for label in ("lock","results"):
            row = json.loads((here/(label+".json")).read_text())
            prior = json.loads((here.parent/("queries/"+label+".json")).read_text())
            if label=="lock":
                row = row["training"]
                prior = prior["training"]
            n,m = row["n"],row["last_fault"]
            self.assertEqual(row["strict_calls"],prior["strict_reference"]["requests"])
            self.assertEqual(n-m,prior["normal"]["101"]["redundant_cases"])
            for name,r in row["models"].items():
                self.assertEqual(r["passed"],n)
                self.assertEqual(r["sequence_equal"],n)
                self.assertEqual(r["state_equal"],n)
                self.assertEqual(r["less"]+r["same"]+r["more"],n)
                self.assertEqual(r["calls"],r["reads"]+r["writes"]+r["checks"])
                self.assertEqual(r["net_saved"],row["strict_calls"]-r["calls"])
                self.assertEqual(r["writes"],row["strict_writes"])
                if name=="last":
                    self.assertEqual(r["net_saved"],n-m)
                    self.assertEqual(r["more"],0)
                    self.assertEqual(r["reads"],4*n)
                    self.assertEqual(r["checks"],n+m)
