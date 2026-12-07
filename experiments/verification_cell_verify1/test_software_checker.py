"""Policy visibility and fresh ordinary-program execution, not model efficacy."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from .model_protocol import Journal, canonical, digest, file_sha
from .software_checker_audit import audit_worker
from .software_checker_worker import rank_and_check, verify_published_runtime
from .software_pair_protocol import pair_cases


def views():
    return [dict(schema="hepta.software-view.v1", context="numeric", specification="unit specification",
                 source=f"def solve(x):\n    return x + {i}\n") for i in range(2)]


class CheckerBoundaryTests(unittest.TestCase):
    def test_backend_published_identity_is_consumed_without_a_second_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            journal = Journal(Path(temporary)/"run", {"schema": "unit-runtime-owner"})
            actual = {"backend": "unit fixture only", "device": "cpu"}
            journal.write("runtime_identity.json", actual)
            path = journal.directory/"runtime_identity.json"
            before = path.read_bytes(), path.stat().st_mtime_ns
            self.assertEqual(verify_published_runtime(journal, actual), actual)
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
            with self.assertRaisesRegex(ValueError, "differs from live"):
                verify_published_runtime(journal, {**actual, "device": "cuda"})
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
            with self.assertRaises(FileExistsError):
                journal.write("runtime_identity.json", actual)

    def simulate(self, strategy, risks, outcomes):
        public, events = views(), []
        def feature(view):
            events.append(("feature", public.index(view)))
            return dict(values=[risks[public.index(view)]], operation_id="unit/"+str(public.index(view)))
        def score(values):
            return values[0]
        def register(decision):
            events.append(("decision", decision["order"]))
        def oracle(index, decision):
            self.assertTrue(any(event[0] == "decision" for event in events))
            events.append(("oracle", index))
            return dict(task_id=digest(public[index]), goal_error=outcomes[index], checked_cases=1)
        result = rank_and_check(public, strategy, feature, score, oracle, register)
        return result, events

    def test_ordinary_does_not_compute_features_and_stops_after_new_success(self):
        measured, events = self.simulate("exact_input_order", [0.9, 0.1], [False, True])
        self.assertEqual(events, [("decision", [0, 1]), ("oracle", 0)])
        self.assertEqual(measured["oracle_calls"], 1)
        self.assertTrue(measured["success"])

    def test_model_ranks_before_feedback_and_failed_first_choice_is_charged(self):
        measured, events = self.simulate("model_raw_then_exact", [0.9, 0.1], [False, True])
        self.assertEqual(events, [("feature", 0), ("feature", 1), ("decision", [1, 0]), ("oracle", 1), ("oracle", 0)])
        self.assertEqual(measured["oracle_calls"], 2)
        self.assertEqual(measured["selected_index"], 0)
        self.assertEqual([row["outcome"]["goal_error"] for row in measured["feedback"]], [True, False])

    def test_exhaustion_is_failure_and_target_in_public_input_is_rejected(self):
        measured, events = self.simulate("exact_input_order", [0.1, 0.9], [True, True])
        self.assertFalse(measured["success"])
        self.assertIsNone(measured["selected_index"])
        self.assertEqual(measured["oracle_calls"], 2)
        public = views()
        public[0]["target"] = 0
        with self.assertRaisesRegex(ValueError, "without hidden labels"):
            rank_and_check(public, "exact_input_order", None, None, None, None)

    def test_actual_fresh_exact_worker_needs_no_model_assets_and_source_audit_detects_tampering(self):
        # A separate unit cohort, not the registered study's development pairs.
        cohort = pair_cases(777311, 2, 8, "unit")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = root/"protocol.json"
            protocol.write_text(canonical(dict(schema="hepta.exact-checker-model-ranking-cost-protocol.v1", checkpoint_sha256="unit-unused")))
            data = root/"cohort.json"
            data.write_text(canonical(cohort))
            output = root/"actual-worker"
            process = subprocess.run([sys.executable, "-m", "experiments.verification_cell_verify1.software_checker_worker",
                "--strategy", "exact_input_order", "--block", "unit", "--protocol", str(protocol),
                "--protocol-sha", file_sha(protocol), "--cohort", str(data), "--cohort-sha", file_sha(data),
                "--checkpoint", str(root/"nonexistent-model"), "--assets", str(root/"nonexistent-assets"),
                "--assets-sha", "unit-unused", "--output", str(output)],
                cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=30)
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads((output/"result.json").read_text())
            self.assertEqual(result["status"], "COMPLETED")
            self.assertEqual(result["tasks_successful"], 12)
            self.assertEqual(result["actual_inference_counters"]["forward_passes"], 0)
            self.assertIsNone(result["model_load_cost"])
            self.assertFalse((output/"features.jsonl").exists())
            audit = audit_worker(output, cohort, None, "exact_input_order")
            self.assertTrue(audit["gates"]["all_pass"])
            rows = [json.loads(line) for line in (output/"pairs.jsonl").read_text().splitlines()]
            rows[0]["feedback"][0]["outcome"]["goal_error"] = not rows[0]["feedback"][0]["outcome"]["goal_error"]
            (output/"pairs.jsonl").write_text("".join(canonical(row)+"\n" for row in rows))
            self.assertFalse(audit_worker(output, cohort, None, "exact_input_order")["gates"]["all_pass"])


if __name__ == "__main__":
    unittest.main()
