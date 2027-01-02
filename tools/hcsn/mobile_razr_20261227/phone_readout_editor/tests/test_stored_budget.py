"""Actual stored-F32 budget regression; synthetic HOST fixtures, never adoption."""
import copy
import json
import math
import struct
import unittest
from test_multi_example_edit import case, run
import test_cli as cli_helpers

class StoredByteBudget(unittest.TestCase):
    def test_rounding_up_cannot_escape_frozen_stored_budget(self):
        c=case();raw,good=run(c)
        self.assertTrue(good["accepted"])
        actual=math.hypot(*(a-b for a,b in zip(struct.unpack("<1988f",raw),struct.unpack("<1988f",c[0]))))
        budget=math.nextafter(actual,0.0)
        self.assertLess(good["fit"]["head_reports"][0]["delta_l2_f64"],budget)
        selected,rejected=run(c,max_stored_update_norm=budget)
        self.assertFalse(rejected["accepted"])
        self.assertEqual(rejected["rejection_code"],"STORED_UPDATE_NORM_EXCEEDED")
        self.assertEqual(rejected["stored_update_norm"],actual)
        self.assertGreater(rejected["stored_update_norm"],budget)
        self.assertEqual(selected,c[0])
        self.assertTrue(rejected["original_preserved_on_rejection"])

    def test_exact_stored_boundary_is_accepted_and_read_back(self):
        c=case();raw,first=run(c)
        budget=math.hypot(*(a-b for a,b in zip(struct.unpack("<1988f",raw),struct.unpack("<1988f",c[0]))))
        selected,report=run(c,max_stored_update_norm=budget)
        self.assertTrue(report["accepted"])
        self.assertEqual(selected,raw)
        self.assertEqual(report["stored_update_norm"],budget)
        self.assertEqual(report["max_stored_update_norm"],budget)
        self.assertFalse(report["business_adoption_allowed"] or report["device_validated"])

    def test_invalid_or_nonpositive_budget_preserves_original(self):
        for budget in (0,-1,float("inf"),float("nan"),True,"10",None):
            with self.subTest(budget=repr(budget)):
                c=case();snapshot=copy.deepcopy(c)
                selected,report=run(c,max_stored_update_norm=budget)
                self.assertFalse(report["accepted"])
                self.assertEqual(report["rejection_code"],"POSITIVE_FINITE_STORED_UPDATE_BUDGET")
                self.assertEqual(selected,c[0]);self.assertEqual(c,snapshot)
                self.assertIsNone(report["candidate_sha256"])
                self.assertIsNone(report["max_stored_update_norm"])

class StoredBudgetCLI(unittest.TestCase):
    setUp=cli_helpers.CommandLine.setUp
    invoke=cli_helpers.CommandLine.invoke
    # Process checks preserve create-only output and duplicate-key rejection.
    def test_over_budget_rejects_without_creating_candidate(self):
        self.data["max_stored_update_norm"]=1e-6
        result=self.invoke()
        self.assertEqual(result.returncode,2,result.stderr)
        report=json.loads(self.report.read_bytes())
        self.assertEqual(report["rejection_code"],"STORED_UPDATE_NORM_EXCEEDED")
        self.assertFalse(report["accepted"] or report["candidate_written"])
        self.assertFalse(self.candidate.exists())
        self.assertEqual(self.original.read_bytes(),self.fixture[0])

    def test_absent_budget_is_not_an_unbounded_default(self):
        del self.data["max_stored_update_norm"]
        result=self.invoke()
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertEqual(json.loads(self.report.read_bytes())["rejection_code"],"FROZEN_REQUEST_FIELDS")
        self.assertFalse(self.candidate.exists())

if __name__=="__main__":
    unittest.main(verbosity=2)
