"""Real prior manufactured record -> no-new-DP filtration; no fake ray auditor."""
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from test_saved_regret import case
import regret_saved
import loss_saved
import loss_filtration as core
import run_saved_filtration as entry
import ray_saved


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def prepared():
    old = case()
    result = regret_saved.audit_saved(*old, {})
    raw = encoded(result)
    hidden = {w["world_index"]: np.asarray(w["hidden"], dtype="<f8") for w in old[2]}
    return old[:2] + [hidden] + old[3:10] + [raw, result,
        dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())]


class Controls(unittest.TestCase):
    def test_complete_original_saved_loss_and_no_new_graph_work(self):
        args = prepared()
        with patch.object(regret_saved.regret_bound, "best_without",
                          side_effect=AssertionError("new graph DP")):
            work = {}
            result = loss_saved.audit_saved(*args, work)
        self.assertEqual(result["status"], "STRICT_CONDITIONAL_VALUE_UPPER")
        self.assertEqual(core.unpack(result["new_value_loss_lower_bound"]), 1-Fraction(.1))
        self.assertFalse(result["exact_gap_strictly_improved"])
        self.assertTrue(result["original_first_unscaled_dual_reverified"])
        self.assertEqual(result["new_graph_DPs"], 0)
        self.assertFalse(result["original_quantitative_owner_authenticated"])
        self.assertFalse(result["ordered_F64_evaluator_bound"])

    def test_changed_full_result_bytes_refuse_before_filtration(self):
        args = prepared()
        args[10] += b" "
        work = {}
        with self.assertRaisesRegex(ValueError, "complete original quantitative"):
            loss_saved.audit_saved(*args, work)
        self.assertNotIn("filtration", work)
        self.assertNotIn("loss_filtration_parent_completions", work)

    def test_consistently_repacked_bad_loss_or_old_dual_rejected(self):
        for field in ("weighted_gap", "lower_bound"):
            args = prepared()
            value = copy.deepcopy(args[11])
            if field == "weighted_gap":
                value["quantitative"]["node_regrets"][0][field] = core.pair(Fraction(0))
            else:
                value["quantitative"]["filtered_dual"][field] = core.pair(Fraction(0))
            raw = encoded(value)
            args[10:] = [raw, value, dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())]
            work = {}
            with self.assertRaises(ValueError):
                loss_saved.audit_saved(*args, work)
            self.assertNotIn("loss_filtration_parent_completions", work)

    def test_once_and_draft_guards(self):
        args = prepared()
        work = {}
        loss_saved.audit_saved(*args, work)
        with self.assertRaisesRegex(ValueError, "one frozen"):
            loss_saved.audit_saved(*args, work)
        with tempfile.TemporaryDirectory() as tmp:
            raw = encoded(dict(status="DRAFT_NOT_EXECUTABLE"))
            (Path(tmp) / "DRIVER_PROTOCOL.json").write_bytes(raw)
            with patch.object(entry, "ROOT", Path(tmp)), patch.object(
                    entry.importlib.util, "spec_from_file_location",
                    side_effect=AssertionError("scientific import")):
                with self.assertRaisesRegex(ValueError, "DRAFT"):
                    entry.execute({}, {}, hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    unittest.main()
