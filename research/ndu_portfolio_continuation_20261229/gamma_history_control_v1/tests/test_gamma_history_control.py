"""Six frozen ordinary methods; only one full candidate and one full reference."""
from pathlib import Path
from time import monotonic_ns
import os
import unittest

from gamma_phase_model_v1 import model
from fixed_law_multimodal_optimizer_v2.control import Work, BudgetStop, OptimizationDeadline
from gamma_history_control_v1 import solve_fixed
from gamma_history_control_v1.capture import retained_call
from gamma_ordinary_support import output_directory, write_new, encode, trace_bytes, failure_trace


def weights_path():
    return str(Path(model.__file__).with_name("weights_source.json").resolve())


def work(limit=100000000):
    return Work(limit, monotonic_ns() + 300000000000)


class GammaHistoryTests(unittest.TestCase):
    def test_complete_history_control_and_independent_reference(self):
        folder, candidate_trace, reference_trace = output_directory("complete"), {}, {}
        raw_weights = Path(weights_path()).read_bytes()
        write_new(folder / "weights.json", raw_weights)
        try:
            result = solve_fixed(weights_path(), work=work(), trace=candidate_trace)
            digest = write_new(folder / "candidate.json", result.document)
            trace_digest = write_new(folder / "candidate_trace.json", trace_bytes(candidate_trace))
            write_new(folder / "CANDIDATE_SEAL.json", encode({
                "candidate_sha256": digest, "trace_sha256": trace_digest,
                "returned": candidate_trace["returned"], "selected": result.selected}))
        except BaseException as primary:
            failure_trace(folder / "candidate_failure.json", candidate_trace, primary)
            raise
        # Seal every original of this full numeric candidate call before reference import.
        from gamma_history_reference_v1.entry import evaluate_reference
        try:
            reference = evaluate_reference(raw_weights, result.selected,
                                           work=work(), trace=reference_trace)
            reference_digest = write_new(folder / "reference.json", reference)
            write_new(folder / "reference_trace.json", trace_bytes(reference_trace))
            write_new(folder / "REFERENCE_SEAL.json",
                      encode({"sha256": reference_digest, "returned": reference_trace["returned"]}))
        except BaseException as primary:
            failure_trace(folder / "reference_failure.json", reference_trace, primary)
            raise
        from gamma_history_reader_v1.relations import check_saved
        report = check_saved(result.document, reference, deadline_ns=monotonic_ns() + 60000000000)
        write_new(folder / "RELATIONS.json", encode(report))
        self.assertEqual(report["status"], "PASS_NUMERIC_RELATIONS")
        self.assertEqual((result.retained_state_count, result.action_count), (91, 182))
        self.assertEqual(report["all_observation_lower_relations"], 36)

    def test_frozen_weights_and_canonical_path_rejections(self):
        folder = output_directory("input_rejections")
        bad = folder / "bad_weights.json"
        raw = bytearray(Path(weights_path()).read_bytes())
        raw[0] = ord("[")
        write_new(bad, bytes(raw))
        original = weights_path()
        noncanonical = str(Path(original).parent) + "/./" + Path(original).name
        for label, filename in (("changed_words", str(bad)), ("noncanonical_path", noncanonical)):
            trace = {}
            with self.assertRaises(ValueError):
                solve_fixed(filename, work=work(), trace=trace)
            self.assertEqual(trace["actual_counts"], {})
            self.assertIsNotNone(trace["primary"])
            write_new(folder / (label + ".json"), trace_bytes(trace))

    def test_invalid_work_never_calls_snapshot(self):
        folder = output_directory("work_rejections")
        class Foreign:
            called = False
            def snapshot(self):
                self.called = True
                raise AssertionError("foreign method must not be invoked")
        foreign, trace = Foreign(), {}
        with self.assertRaises(TypeError):
            solve_fixed(weights_path(), work=foreign, trace=trace)
        self.assertFalse(foreign.called)
        write_new(folder / "foreign.json", trace_bytes(trace))
        broken, trace = work(), {}
        broken.by_kind = {str(i): 0 for i in range(257)}
        calls = []
        broken.snapshot = lambda: calls.append("forbidden")
        with self.assertRaises(ValueError):
            solve_fixed(weights_path(), work=broken, trace=trace)
        self.assertEqual(calls, [])
        self.assertEqual(len(broken.by_kind), 257)
        write_new(folder / "oversized_map.json", trace_bytes(trace))

    def test_zero_budget_and_persistent_deadline(self):
        folder = output_directory("budget_rejections")
        expired = work()
        expired.expired = True
        for label, budget, expected in (("budget", work(0), BudgetStop),
                                        ("deadline", expired, OptimizationDeadline)):
            trace = {}
            with self.assertRaises(expected):
                solve_fixed(weights_path(), work=budget, trace=trace)
            self.assertEqual(trace["actual_counts"], {})
            self.assertFalse(trace["returned"])
            write_new(folder / (label + ".json"), trace_bytes(trace))

    def test_local_return_survives_atomic_late_deadline(self):
        folder, budget = output_directory("synthetic_late_return"), work(1024)
        trace = {"calls": [], "actual_counts": {}}
        original = {"synthetic_return_marker": "retained"}
        def return_then_expire():
            budget.expired = True
            return original
        with self.assertRaises(OptimizationDeadline):
            try:
                retained_call(budget, trace, "synthetic_local_return", 32,
                              return_then_expire, lambda value: value)
            except BaseException as primary:
                trace["primary"], trace["primary_traceback"] = primary, primary.__traceback__
                trace["work_after"] = budget.snapshot()
                raise
        row = trace["calls"][0]
        self.assertIs(row["value"], original)
        self.assertTrue(row["local_returned"])
        self.assertFalse(row["outer_completed"])
        write_new(folder / "trace.json", trace_bytes(trace))

    def test_reference_rejects_unknown_policy_before_count_terms(self):
        folder = output_directory("reference_input_rejection")
        root = Path(os.environ["GAMMA_HISTORY_ORDINARY_OUT"])
        self.assertTrue((root / "complete" / "CANDIDATE_SEAL.json").is_file(),
                        "full candidate originals must precede reference import")
        from gamma_history_reference_v1.entry import evaluate_reference
        trace = {}
        with self.assertRaises(ValueError):
            evaluate_reference(Path(weights_path()).read_bytes(), ("UNKNOWN",) * 73,
                               work=work(), trace=trace)
        self.assertNotIn("exact_state_prefix", trace)
        self.assertNotIn("h_calls", trace)
        self.assertFalse(trace["returned"])
        write_new(folder / "trace.json", trace_bytes(trace))


if __name__ == "__main__":
    unittest.main(verbosity=2)
