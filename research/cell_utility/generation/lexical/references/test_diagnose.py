"""Post-hoc error histogram and corrected-trial arithmetic."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

from .diagnose import summarize


class Audit(unittest.TestCase):
    def test_two_faults_vs_one(self):
        panel = SimpleNamespace(trial=np.repeat(np.arange(3),3),
                                ordinal=np.tile(np.arange(3),3),detail=2,phone=1,
                                y=np.tile([0,1,2],3))
        valid = np.array([1,1,1,1,1,0,0,1,0],bool)
        strict = valid.copy()
        strict[2] = False
        record = summarize(panel,valid,strict)
        row = record["method"]
        self.assertEqual((row["exact"],row["one"],row["two"]),(1,1,1))
        self.assertEqual(row["third_only"],1)
        self.assertEqual(row["third_first_after_customer"],1)
        self.assertEqual(row["perfect_after_free_first"],2)
        self.assertEqual(record["with_details"]["exact"],0)

    def test_published_histograms(self):
        source = Path(__file__).resolve().parent
        audit = json.loads((source/"diagnostic.json").read_text())
        panels = json.loads((source/"results.json").read_text())["panels"]
        self.assertEqual(set(audit),set(panels))
        for name,panel in panels.items():
            model = panel["models"]["full"]
            diagnostic = audit[name]
            method = diagnostic["method"]
            self.assertEqual(method["total_failures"],panel["population"]["steps"]-model["correct"])
            self.assertEqual(method["third_first"],model["errors"]["first_error_by_step"][2])
            for which,key in (("method","trials"),("with_details","with_details")):
                row = diagnostic[which]
                self.assertEqual(row["exact"],model[key])
                self.assertEqual(sum(row[k] for k in ("exact","one","two","three","four_plus")),
                                 diagnostic["trials"])
                self.assertEqual(row["perfect_after_free_first"],row["exact"]+row["one"])
                self.assertLessEqual(row["third_only"],min(row["one"],row["third_first"]))
                self.assertLessEqual(row["perfect_with_details"],row["perfect_with_any_tool"])
                self.assertLessEqual(row["perfect_with_any_tool"],row["exact"])
