"""Small synthetic contract tests; no model, native invocation or remote host."""
import copy
import importlib.util
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("loop_contract", HERE / "RUN_LOOP.py")
loop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop)


def fixture(logits=None, recommend_act=False):
    baseline_bytes = struct.pack("<ff", 1.0, 0.0) * 72
    logits = baseline_bytes if logits is None else logits
    labels = {"rows": [{"index": i, "parent_correct": i < 52} for i in range(72)]}
    p = {"expected_adapters": {"stage": {"bytes": 1, "sha256": "fixture"},
                              "restored": {"bytes": 1, "sha256": "fixture"}},
         "new_sources": {"SEMANTIC_HEAD.py": {"bytes": 1, "sha256": "source-fixture"}},
         "action_profile_id": "profile-fixture", "temperature": 1.0, "action_optimizer_admitted": True}
    observations, rows = [], []
    for i in range(72):
        raw = logits[8 * i:8 * i + 8]
        z0, z1 = struct.unpack("<ff", raw)
        prob, recommendation = (0.9, "RESEARCH_ONLY_ACT_CANDIDATE") if recommend_act else (0.7, "ESCALATE_RESEARCH_ONLY")
        item = {"index": i, "raw_action": int(z0 < z1), "v2_ACT_probability": prob,
                "recommendation": recommendation, "inference_report": {
                    "frozen_profile_id": p["action_profile_id"], "training_only_temperature": 1.0,
                    "status": "FROZEN_TRAIN_TEMPERATURE_RESEARCH_ONLY", "ood_abstentions": 0,
                    "model_or_trade_permission": False, "recommendations": [recommendation],
                    "action_correct_probs": [prob]}}
        if i >= 32:
            item.update(parent_correct=labels["rows"][i]["parent_correct"], target=int(i >= 52))
        observations.append(item)
        rows.append({"index": i, "actual_logits": loop.pin(raw)})
    result = {"phase": "stage", "evaluated_adapter": p["expected_adapters"]["stage"],
              "source": p["new_sources"]["SEMANTIC_HEAD.py"], "v2_observations": observations,
              "rows": rows, "status": "passed", "decision": "ACCEPT", "gates": {"invented": True}}
    baseline = {"diagnostic_ACT40": {"raw_correct": 20, "recommendation_diagnostic_cost_mean": 0.5,
                                    "v2_covered": 40}, "v2_observations": copy.deepcopy(observations)}
    return result, logits, baseline, baseline_bytes, labels, p


class GateTests(unittest.TestCase):
    def call(self, values):
        result, logits, baseline, original, labels, p = values
        return loop.actual_gate(result, logits, baseline, original, labels, result["phase"], p)

    def test_complete_original_outputs_are_accepted(self):
        values = fixture()
        values[0]["decision"] = "REJECT"
        actual = self.call(values)
        self.assertEqual(actual["decision"], "ACCEPT")
        self.assertTrue(actual["all_72_logits_equal"])

    def test_forged_passed_flag_does_not_hide_actual_keep_regression(self):
        raw = struct.pack("<ff", 2.0, 0.0) + struct.pack("<ff", 1.0, 0.0) * 71
        actual = self.call(fixture(raw))
        self.assertEqual(actual["decision"], "REJECT")
        self.assertEqual(actual["mismatched_logit_rows"], [0])
        self.assertFalse(actual["gates"]["PRICE32_ACT2_logits_byte_preserved"])

    def test_raw_accuracy_is_computed_from_actual_bytes(self):
        raw = struct.pack("<ff", 1.0, 0.0) * 32 + struct.pack("<ff", 0.0, 1.0) * 20 + struct.pack("<ff", 1.0, 0.0) * 20
        actual = self.call(fixture(raw))
        self.assertEqual(actual["raw_correct"], 0)
        self.assertFalse(actual["gates"]["ACT40_raw_correct_not_lower"])

    def test_v2_cost_is_computed_from_actual_recommendations(self):
        actual = self.call(fixture(recommend_act=True))
        self.assertEqual(actual["recommendation_cost_mean"], 1.5)
        self.assertFalse(actual["gates"]["ACT40_recommendation_cost_not_higher"])

    def test_raw_report_must_bind_output_words(self):
        values = fixture()
        values[0]["rows"][0]["actual_logits"]["sha256"] = "wrong"
        with self.assertRaisesRegex(ValueError, "binds actual bytes"):
            self.call(values)

    def test_profile_change_is_rejected(self):
        values = fixture()
        values[0]["v2_observations"][0]["inference_report"]["training_only_temperature"] = 2.0
        with self.assertRaisesRegex(ValueError, "fixed actual inference profile"):
            self.call(values)

    def test_nonfinite_actual_logits_are_rejected(self):
        values = fixture(struct.pack("<ff", math.nan, 0.0) + struct.pack("<ff", 1.0, 0.0) * 71)
        with self.assertRaisesRegex(ValueError, "finite actual logits"):
            self.call(values)

    def test_missing_actual_row_is_rejected(self):
        values = fixture()
        values[0]["v2_observations"].pop()
        with self.assertRaisesRegex(ValueError, "complete actual inference axis"):
            self.call(values)

    def test_original_admitted_OOD_list_none_reaches_coverage_gate(self):
        raw = struct.pack("<ff", 1.0, 0.0) * 32 + struct.pack("<ff", 12.0, 0.0) + struct.pack("<ff", 1.0, 0.0) * 39
        values = fixture(raw)
        row = values[0]["v2_observations"][32]
        row.update(v2_ACT_probability=None, recommendation="ESCALATE_OOD_ACTION_LOGIT_SHIFT")
        row["inference_report"].update(action_correct_probs=[None], recommendations=[row["recommendation"]], ood_abstentions=1)
        actual = self.call(values)
        self.assertEqual(actual["decision"], "REJECT")
        self.assertEqual(actual["v2_coverage"], 39)
        self.assertFalse(actual["gates"]["ACT40_coverage_not_lower"])
        self.assertTrue(actual["gates"]["PRICE32_ACT2_logits_byte_preserved"])

    def test_whole_none_cannot_impersonate_admitted_OOD_return(self):
        values = fixture()
        row = values[0]["v2_observations"][32]
        row.update(v2_ACT_probability=None, recommendation="ESCALATE_OOD_ACTION_LOGIT_SHIFT")
        row["inference_report"].update(action_correct_probs=None, recommendations=[row["recommendation"]])
        with self.assertRaisesRegex(ValueError, "original admitted inference probability list"):
            self.call(values)


class ProcessFailureTests(unittest.TestCase):
    def test_malformed_partial_result_does_not_hide_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "stage_evaluation").mkdir()
            (root / "stage_evaluation/RESULT.json").write_text("{partial")
            proc = mock.Mock(pid=12345, returncode=-15)
            proc.poll.return_value = -15
            proc.wait.side_effect = subprocess.TimeoutExpired("synthetic-evaluator", 135)
            with mock.patch.object(loop.subprocess, "Popen", return_value=proc) as launch:
                with self.assertRaises(RuntimeError) as caught:
                    loop.run_semantic(root, root / "protocol.json", {"paths": {"temporary_root": str(root / "tmp")}}, "stage", root, [], None)
            self.assertEqual(launch.call_args.kwargs["env"]["TMPDIR"], str(root / "tmp"))
            self.assertIsInstance(caught.exception.__cause__, subprocess.TimeoutExpired)
            saved = json.loads((root / "stage.process.json").read_text())
            self.assertEqual(saved["process_error"]["type"], "TimeoutExpired")
            self.assertEqual(saved["result_read_error"]["type"], "JSONDecodeError")

    def test_timeout_is_preserved_when_bounded_child_cleanup_also_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc = mock.Mock(pid=12345, returncode=None)
            proc.poll.return_value = None
            proc.wait.side_effect = subprocess.TimeoutExpired("synthetic-evaluator", 135)
            records = []
            with mock.patch.object(loop.subprocess, "Popen", return_value=proc), \
                 mock.patch.object(loop.os, "killpg", side_effect=ProcessLookupError("synthetic cleanup failure")):
                with self.assertRaisesRegex(RuntimeError, "original recorded") as caught:
                    loop.run_semantic(root, root / "protocol.json", {"paths": {"temporary_root": str(root / "tmp")}}, "stage", root, records, None)
            self.assertIsInstance(caught.exception.__cause__, subprocess.TimeoutExpired)
            saved = json.loads((root / "stage.process.json").read_text())
            self.assertEqual(saved["process_error"]["type"], "TimeoutExpired")
            self.assertFalse(saved["child_termination_confirmed"])
            self.assertEqual(len(saved["child_cleanup_errors"]), 2)


if __name__ == "__main__":
    assert "torch" not in sys.modules
    unittest.main(verbosity=2)
