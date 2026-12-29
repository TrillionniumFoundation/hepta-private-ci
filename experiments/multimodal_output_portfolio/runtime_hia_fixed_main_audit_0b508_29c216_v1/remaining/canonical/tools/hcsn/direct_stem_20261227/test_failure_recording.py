"""Fault-injection tests for evidence persistence; CPU NumPy only."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np

from . import failure_recording as recording


def strict_json(path):
    def reject_constant(text):
        raise AssertionError("Nonstandard JSON constant: "+text)
    return json.loads(Path(path).read_text(), parse_constant=reject_constant)


class FailureRecordingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.report_path = self.root/"qualification.json"
        self.artifacts = self.root/"qualification_artifacts"
        self.report_path.write_text('{"status":"running"}\n')
        self.report = dict(status="completed", passed=True, checks={
            "state_range": dict(passed=True, maximum=1.),
            "rollback_exact": dict(passed=True, maximum_absolute_difference=0.)})

    def test_exception_after_accumulation_persists_evidence_and_traceback(self):
        raw = {}
        self.report["status"] = "running"
        with self.assertRaisesRegex(RuntimeError, "injected after hidden output"):
            with recording.record_run(self.report_path, self.artifacts, self.report, raw):
                raw["inputs"] = np.arange(24, dtype=np.float32).reshape(2, 3, 4)
                raw["sequential.hidden"] = raw["inputs"][:, ::-1, :].copy()
                raise RuntimeError("injected after hidden output")
        saved = strict_json(self.report_path)
        self.assertEqual((saved["status"], saved["passed"], saved["error_type"]),
                         ("failed", False, "RuntimeError"))
        self.assertIn("test_exception_after_accumulation", saved["traceback"])
        self.assertIn("injected after hidden output", saved["traceback"])
        with np.load(saved["raw_outputs"]["path"], allow_pickle=False) as archive:
            self.assertEqual(set(archive.files), set(raw))
            for key, value in raw.items():
                np.testing.assert_array_equal(archive[key], value)
        self.assertEqual(saved["checks"], self.report["checks"])

    def test_nonfinite_json_tags_and_raw_float32_payload_bits(self):
        bits = np.array([0x7fc00001, 0x7fc12345, 0xffc01000, 0x7f800000,
                         0xff800000, 0x80000000, 0x00000000, 0x3f800000], dtype="<u4")
        values = bits.view("<f4")
        self.report.update(status="failed", passed=False,
                           measurements=dict(maximum=np.float32(np.nan),
                               nested=[float("inf"), np.array([-np.inf, .5])]))
        saved = recording.finalize_run(self.report_path, self.artifacts, self.report,
                                        {"observations": values})
        decoded = strict_json(self.report_path)
        self.assertEqual(saved, decoded)
        tag = recording.NONFINITE_TAG
        self.assertEqual(decoded["measurements"], dict(maximum={tag: "NaN"},
                          nested=[{tag: "+Infinity"}, [{tag: "-Infinity"}, .5]]))
        with np.load(decoded["raw_outputs"]["path"], allow_pickle=False) as archive:
            self.assertEqual(archive["observations"].dtype, values.dtype)
            np.testing.assert_array_equal(archive["observations"].view("<u4"), bits)
        self.assertTrue(np.isnan(self.report["measurements"]["maximum"]))

    def test_archive_failure_preserves_independent_npy_arrays_and_failed_json(self):
        raw = {"inputs": np.linspace(-1., 1., 17, dtype=np.float32),
               "state": np.arange(12, dtype=np.int64).reshape(3, 4)}
        with mock.patch.object(recording, "_write_npz", side_effect=OSError("injected compressor failure")):
            saved = recording.finalize_run(self.report_path, self.artifacts, self.report, raw)
        self.assertEqual((saved["status"], saved["passed"]), ("failed", False))
        self.assertEqual(saved["raw_outputs"]["format"], "npy_fallback")
        self.assertEqual(saved["raw_outputs"]["persisted_arrays"], len(raw))
        self.assertEqual(strict_json(self.report_path), saved)
        self.assertIn("injected compressor failure", saved["failure_recording"]["errors"][0]["traceback"])
        for key, original in raw.items():
            restored = np.load(saved["raw_outputs"]["arrays"][key]["path"], allow_pickle=False)
            np.testing.assert_array_equal(restored, original)
        self.assertFalse((self.artifacts/"numerical_outputs.npz").exists())
        self.assertFalse(list(self.artifacts.glob(".numerical_outputs.npz.*")))

    def test_runtime_error_survives_secondary_archive_failure(self):
        raw = {"partial.hidden": np.array([.125, -.25], dtype=np.float32)}
        with mock.patch.object(recording, "_write_npz", side_effect=OSError("secondary archive failure")):
            with self.assertRaisesRegex(ValueError, "primary execution failure"):
                with recording.record_run(self.report_path, self.artifacts, self.report, raw):
                    raise ValueError("primary execution failure")
        saved = strict_json(self.report_path)
        self.assertEqual(saved["error_type"], "ValueError")
        self.assertEqual(saved["error"], "primary execution failure")
        self.assertIn("secondary archive failure", saved["failure_recording"]["errors"][0]["traceback"])
        restored = np.load(saved["raw_outputs"]["arrays"]["partial.hidden"]["path"], allow_pickle=False)
        np.testing.assert_array_equal(restored, raw["partial.hidden"])

    def test_first_keyboard_interrupt_is_recorded_then_reraised(self):
        raw = {"partial.state": np.array([.25, .75], dtype=np.float32)}
        with self.assertRaises(KeyboardInterrupt):
            with recording.record_run(self.report_path, self.artifacts, self.report, raw):
                raise KeyboardInterrupt("injected first interrupt")
        saved = strict_json(self.report_path)
        self.assertEqual((saved["status"], saved["passed"], saved["error_type"]),
                         ("failed", False, "KeyboardInterrupt"))
        self.assertEqual(saved["raw_outputs"]["persisted_arrays"], 1)

    def test_rejected_object_array_does_not_discard_valid_numeric_arrays(self):
        raw = {"good": np.array([7., 9.], dtype=np.float32),
               "bad": np.array([{"not": "numeric evidence"}], dtype=object)}
        saved = recording.finalize_run(self.report_path, self.artifacts, self.report, raw)
        self.assertEqual((saved["status"], saved["passed"]), ("failed", False))
        self.assertEqual(saved["raw_outputs"]["supplied_arrays"], 2)
        self.assertEqual(saved["raw_outputs"]["persisted_arrays"], 1)
        self.assertEqual(saved["failure_recording"]["errors"][0]["array_key"], "bad")
        with np.load(saved["raw_outputs"]["path"], allow_pickle=False) as archive:
            self.assertEqual(archive.files, ["good"])
            np.testing.assert_array_equal(archive["good"], raw["good"])

    def test_cross_profile_diagnostic_never_recomputes_numeric_gates(self):
        original = copy.deepcopy(self.report["checks"])
        comparison = dict(passed=False, atol=.0002, rtol=.00002,
                          outputs={"hidden": dict(passed=False, maximum_absolute_difference=.003)})
        unchanged_comparison = copy.deepcopy(comparison)
        self.report["cpu_vs_requested_device"] = recording.diagnostic_only(
            comparison, description="CPU versus requested device; frozen gates are within profile")
        saved = recording.finalize_run(self.report_path, self.artifacts, self.report, {})
        self.assertEqual((saved["status"], saved["passed"]), ("completed", True))
        self.assertEqual(saved["checks"], original)
        self.assertEqual(comparison, unchanged_comparison)
        self.assertEqual(saved["cpu_vs_requested_device"]["gate_scope"], "diagnostic_only")
        self.assertFalse(saved["cpu_vs_requested_device"]["included_in_overall_passed"])
        self.assertFalse(saved["failure_recording"]["numeric_checks_recomputed"])

    def test_a_failed_numeric_gate_remains_a_failed_numeric_gate(self):
        self.report["checks"]["state_range"] = dict(passed=False, maximum=1.5)
        self.report["passed"] = False
        saved = recording.finalize_run(self.report_path, self.artifacts, self.report, {})
        self.assertEqual((saved["status"], saved["passed"]), ("completed", False))
        self.assertEqual(saved["checks"], self.report["checks"])

    def test_final_reports_and_prior_raw_evidence_are_immutable(self):
        recording.finalize_run(self.report_path, self.artifacts, self.report, {"x": np.array([1.])})
        before_report = self.report_path.read_bytes()
        before_raw = (self.artifacts/"numerical_outputs.npz").read_bytes()
        with self.assertRaisesRegex(FileExistsError, "already finalized"):
            recording.finalize_run(self.report_path, self.artifacts, self.report, {"x": np.array([2.])})
        self.assertEqual(self.report_path.read_bytes(), before_report)
        self.assertEqual((self.artifacts/"numerical_outputs.npz").read_bytes(), before_raw)

    def test_nonstandard_diagnostic_object_and_cycle_are_explicit(self):
        cyclic = []
        cyclic.append(cyclic)
        self.report["diagnostics"] = dict(cycle=cyclic, complex_value=1+2j)
        saved = recording.finalize_run(self.report_path, self.artifacts, self.report, {})
        self.assertEqual(strict_json(self.report_path), saved)
        self.assertIn("__hcsn_diagnostic_cycle__", saved["diagnostics"]["cycle"][0])
        self.assertIn("__hcsn_unserializable_diagnostic__", saved["diagnostics"]["complex_value"])

    def test_reserved_numpy_keyword_names_still_roundtrip_as_arrays(self):
        raw = {"file": np.array([5], dtype=np.int32), "allow_pickle": np.array([False])}
        saved = recording.finalize_run(self.report_path, self.artifacts, self.report, raw)
        with np.load(saved["raw_outputs"]["path"], allow_pickle=False) as archive:
            self.assertEqual(set(archive.files), set(raw))
            for key, value in raw.items():
                np.testing.assert_array_equal(archive[key], value)

    def test_unwritable_final_report_is_raised_and_raw_evidence_survives(self):
        original_replace = recording.os.replace
        def inject_destination_error(source, destination):
            if Path(destination) == self.report_path:
                raise PermissionError("injected unavailable report destination")
            return original_replace(source, destination)
        with mock.patch.object(recording.os, "replace", side_effect=inject_destination_error):
            with self.assertRaisesRegex(PermissionError, "unavailable report destination"):
                recording.finalize_run(self.report_path, self.artifacts, self.report,
                                       {"completed.hidden": np.array([1., 2.], dtype=np.float32)})
        self.assertEqual(strict_json(self.report_path), {"status": "running"})
        with np.load(self.artifacts/"numerical_outputs.npz", allow_pickle=False) as archive:
            np.testing.assert_array_equal(archive["completed.hidden"], [1., 2.])


if __name__ == "__main__":
    unittest.main()
