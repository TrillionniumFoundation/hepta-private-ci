"""Regression tests for diagnostic-only CellSplit performance comparison."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from hepta_cell_split_perf_gate import InvalidEvidence, MODES, SCOPES, analyze


def synthetic_matrix():
    runs = []
    for scopes in SCOPES:
        for mode in MODES:
            speed = {
                "no_split": 1.0,
                "logical_split": 1.2,
                "optimized_logical_split": 1.5,
                "physical_split": 1.1,
            }[mode]
            work = 1000
            optimized = mode == "optimized_logical_split"
            runs.append(
                {
                    "mode": mode,
                    "scopes": scopes,
                    "attempted_request_trace_sha256": "b" * 64,
                    "attempted": work,
                    "completed": work,
                    "failed_requests": 0,
                    "elapsed_seconds": 10 / speed,
                    "p50_ms": 2 if not optimized else 1,
                    "p95_ms": 5 if not optimized else 3,
                    "p99_ms": 10 if not optimized else 7,
                    "cpu_seconds": 30 if not optimized else 20,
                    "rss_peak_bytes": 10000000,
                    "communication_bytes": 100000 if not optimized else 70000,
                    "native_backend_calls": 1000 if not optimized else 250,
                    "native_batch_requests": 0 if not optimized else 1000,
                    "fsync_count": 500 if not optimized else 125,
                    "lock_wait_ms": 500 if not optimized else 200,
                    "recovery_ms": 100,
                    "negative_transfer_rate": 0,
                }
            )
    return {
        "schema": "hepta.cell-split.performance.v1",
        "source_sha": "a" * 40,
        "hardware_id": "test-fixture-not-attested",
        "model_digest": "test-model",
        "workload_digest": "synthetic-workload",
        "runs": runs,
    }


class CellSplitPerformanceGateTests(unittest.TestCase):
    def test_complete_four_by_four_matrix_remains_diagnostic(self):
        result = analyze(synthetic_matrix())
        self.assertTrue(result["comparative_gate_passed"])
        self.assertEqual(len(result["comparisons"]), 4)
        self.assertFalse(result["production_evidence_verified"])
        self.assertFalse(result["production_activation_authorized"])

    def test_reject_changed_trace_despite_identical_request_counts(self):
        packet = synthetic_matrix()
        packet["runs"][7]["attempted_request_trace_sha256"] = "c" * 64
        with self.assertRaisesRegex(InvalidEvidence, "frozen request trace"):
            analyze(packet)
        packet = synthetic_matrix()
        packet["runs"][0].pop("attempted_request_trace_sha256")
        with self.assertRaisesRegex(InvalidEvidence, "attempted request trace"):
            analyze(packet)
        packet = synthetic_matrix()
        packet["runs"][7]["attempted"] = 999
        packet["runs"][7]["completed"] = 999
        with self.assertRaisesRegex(InvalidEvidence, "frozen workload size"):
            analyze(packet)

    def test_physical_split_must_not_regress_against_no_change(self):
        packet = synthetic_matrix()
        candidate = next(
            row
            for row in packet["runs"]
            if row["scopes"] == 4096 and row["mode"] == "physical_split"
        )
        candidate["elapsed_seconds"] = 12
        result = analyze(packet)
        self.assertFalse(result["comparative_gate_passed"])
        self.assertTrue(
            any(
                "4096: physical throughput" in reason for reason in result["violations"]
            )
        )
        self.assertFalse(result["production_activation_authorized"])

    def test_reject_missing_and_duplicate_runs(self):
        packet = synthetic_matrix()
        packet["runs"].pop()
        with self.assertRaises(InvalidEvidence):
            analyze(packet)
        packet = synthetic_matrix()
        packet["runs"][1] = packet["runs"][0]
        with self.assertRaises(InvalidEvidence):
            analyze(packet)

    def test_detect_p99_and_communication_regression(self):
        packet = synthetic_matrix()
        target = next(
            row
            for row in packet["runs"]
            if row["scopes"] == 1024 and row["mode"] == "optimized_logical_split"
        )
        target["p99_ms"] = 20
        target["communication_bytes"] = 200000
        result = analyze(packet)
        self.assertFalse(result["comparative_gate_passed"])
        self.assertTrue(any("1024: optimized p99" in x for x in result["violations"]))
        self.assertFalse(result["production_activation_authorized"])

    def test_p50_p95_regressions_are_independent_gate_failures(self):
        packet = synthetic_matrix()
        optimized = next(
            row
            for row in packet["runs"]
            if row["scopes"] == 256 and row["mode"] == "optimized_logical_split"
        )
        physical = next(
            row
            for row in packet["runs"]
            if row["scopes"] == 1024 and row["mode"] == "physical_split"
        )
        optimized["p95_ms"] = 6
        physical["p50_ms"] = 3
        result = analyze(packet)
        self.assertFalse(result["comparative_gate_passed"])
        self.assertTrue(any("256: optimized p95" in x for x in result["violations"]))
        self.assertTrue(any("1024: physical p50" in x for x in result["violations"]))
        self.assertFalse(result["production_activation_authorized"])

    def test_exact_u64_accounting_never_rounds_terminal_mismatch(self):
        packet = synthetic_matrix()
        packet["runs"][0]["attempted"] = (1 << 53) + 1
        packet["runs"][0]["completed"] = 1 << 53
        packet["runs"][0]["failed_requests"] = 0
        with self.assertRaisesRegex(InvalidEvidence, "inconsistent terminal request"):
            analyze(packet)

    def test_u64_counters_reject_float_bool_negative_and_overflow(self):
        for invalid in (1.0, True, -1, 1 << 64):
            with self.subTest(invalid=invalid):
                packet = synthetic_matrix()
                packet["runs"][0]["native_backend_calls"] = invalid
                with self.assertRaisesRegex(InvalidEvidence, "exact unsigned 64-bit"):
                    analyze(packet)

    def test_exact_unsigned_rss_and_large_communication_counts(self):
        packet = synthetic_matrix()
        packet["runs"][0]["rss_peak_bytes"] = 1024.5
        with self.assertRaisesRegex(InvalidEvidence, "exact unsigned 64-bit"):
            analyze(packet)
        packet = synthetic_matrix()
        packet["runs"][0]["rss_peak_bytes"] = 1 << 64
        with self.assertRaisesRegex(InvalidEvidence, "exact unsigned 64-bit"):
            analyze(packet)
        packet = synthetic_matrix()
        for row in packet["runs"]:
            row["communication_bytes"] = (1 << 64) - 1
        result = analyze(packet)
        self.assertEqual(
            result["comparisons"][0]["no_split"]["communication_bytes"],
            (1 << 64) - 1,
        )
        self.assertFalse(result["production_evidence_verified"])

    def test_u64_per_request_cost_regressions_below_float_precision_are_rejected(self):
        packet = synthetic_matrix()
        for row in packet["runs"]:
            row["communication_bytes"] = 1 << 53
            row["fsync_count"] = 1 << 53
        optimized = next(
            row
            for row in packet["runs"]
            if row["scopes"] == 1024 and row["mode"] == "optimized_logical_split"
        )
        physical = next(
            row
            for row in packet["runs"]
            if row["scopes"] == 4096 and row["mode"] == "physical_split"
        )
        optimized["communication_bytes"] += 1
        optimized["fsync_count"] += 1
        physical["communication_bytes"] += 1
        physical["fsync_count"] += 1
        result = analyze(packet)
        self.assertFalse(result["comparative_gate_passed"])
        for message in (
            "1024: optimized communication_per_request_bytes",
            "1024: optimized fsync_per_request",
            "4096: physical communication_per_request_bytes",
            "4096: physical fsync_per_request",
        ):
            self.assertTrue(
                any(message in reason for reason in result["violations"]), message
            )

    def test_reject_nonfinite_and_inconsistent_measurements(self):
        packet = synthetic_matrix()
        packet["runs"][0]["cpu_seconds"] = float("nan")
        with self.assertRaises(InvalidEvidence):
            analyze(packet)
        packet = synthetic_matrix()
        packet["runs"][0]["completed"] = 1001
        with self.assertRaises(InvalidEvidence):
            analyze(packet)
        packet = synthetic_matrix()
        packet["runs"][0]["p95_ms"] = 99
        with self.assertRaises(InvalidEvidence):
            analyze(packet)

    def test_failure_fraction_regressions_survive_u64_float_rounding(self):
        packet = synthetic_matrix()
        for row in packet["runs"]:
            row["attempted"] = 1 << 54
            row["completed"] = 1 << 53
            row["failed_requests"] = 1 << 53
        for scope, mode in (
            (1024, "optimized_logical_split"),
            (4096, "physical_split"),
        ):
            candidate = next(
                row
                for row in packet["runs"]
                if row["scopes"] == scope and row["mode"] == mode
            )
            candidate["failed_requests"] += 1
            candidate["completed"] -= 1
        result = analyze(packet)
        self.assertFalse(result["comparative_gate_passed"])
        self.assertIn("1024: optimized failure rate regressed", result["violations"])
        self.assertIn("4096: physical failure rate regressed", result["violations"])

    def test_overflowing_inputs_and_derived_rates_are_invalid_evidence(self):
        for field, value in (("cpu_seconds", 10**400), ("elapsed_seconds", 1e-320)):
            with self.subTest(field=field):
                packet = synthetic_matrix()
                packet["runs"][0][field] = value
                with self.assertRaisesRegex(InvalidEvidence, "non-finite"):
                    analyze(packet)

    def test_comparison_overflow_and_non_object_packets_are_rejected(self):
        for packet in (None, [], "not-an-object"):
            with self.subTest(packet=packet):
                with self.assertRaisesRegex(InvalidEvidence, "must be an object"):
                    analyze(packet)
        packet = synthetic_matrix()
        packet["runs"][0]["elapsed_seconds"] = 1e308
        packet["runs"][3]["elapsed_seconds"] = 1e-305
        with self.assertRaisesRegex(InvalidEvidence, "non-finite comparative"):
            analyze(packet)


if __name__ == "__main__":
    unittest.main()
