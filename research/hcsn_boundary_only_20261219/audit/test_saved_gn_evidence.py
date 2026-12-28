"""In-memory controls on already observed records; no simulation or fitting."""

import ast
import copy
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import collect_saved_gn as evidence


BASE = Path(__file__).resolve().parents[1] / "qvi_unknown_state_gn_v1"


def encoded(value):
    return json.dumps(value, allow_nan=False).encode()


def packed(arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue()


class SavedGnEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = BASE / "development_ac23_level0"
        if not (cls.directory / "result.json").exists():
            raise unittest.SkipTest("Already observed ac23 level-0 raw evidence is required")
        cls.bundle = evidence.Bundle(cls.directory)
        cls.protocol = cls.bundle.document("receipt.json")["protocol"]
        cls.gn = cls.bundle.document("latent_gn_before_forecast.json")
        cls.calibration = cls.bundle.document("latent_gn_calibration0_before_forecast.json")

    def inspect(self, overrides=None):
        return evidence.inspect_case(self.directory, bundle=evidence.Bundle(self.directory, overrides))

    def check_gn(self, record):
        return evidence.check_fit(record, self.protocol, "latent_gn", 3, 48)

    def altered_report(self, report, overrides):
        aggregate = copy.deepcopy(self.bundle.document("result.json"))
        aggregate["methods"]["latent_gn"] = report
        overrides.update({"result.json": encoded(aggregate), "latent_gn_report.json": encoded(report)})

    def test_observed_levels_admit_without_numerical_replay(self):
        with patch.object(np.random, "default_rng", side_effect=AssertionError("RNG forbidden")):
            analysis = evidence.inspect_cases([BASE / "development_ac23_level0", BASE / "development_ac23_level1"])
        self.assertEqual(analysis["evidence_status"], "valid", analysis)
        self.assertEqual([case["level"] for case in analysis["cases"]], [0, 1])
        for case in analysis["cases"]:
            self.assertEqual(case["source_identity"]["commit"], evidence.SOURCE_COMMIT)
            self.assertEqual(case["paired_start_gradient_comparisons"], 2)
            self.assertTrue(all(arm["scientific_gate_pass"] for arm in case["arms"].values()))
            costs = case["costs"]
            self.assertFalse(costs["full_standalone_cost_known"])
            self.assertEqual(costs["template_qvi_solves_not_in_stage_counts"], 3)
            self.assertIsNone(costs["template_seconds"])
            self.assertIsNone(costs["final_save_seconds"])
            self.assertAlmostEqual(costs["unallocated_process_seconds"],
                                   costs["process_wall_seconds_before_final_save"] - costs["reported_stage_seconds_once"])
            self.assertTrue(all(arm["raw_prefix_loss_checked"] for arm in case["arms"].values()))
        parsed = ast.parse(Path(evidence.__file__).read_text())
        imports = [node.module for node in ast.walk(parsed) if isinstance(node, ast.ImportFrom)]
        imports += [alias.name for node in ast.walk(parsed) if isinstance(node, ast.Import) for alias in node.names]
        self.assertFalse(any(name and any(token in name for token in ("scipy", "qvi_dynamic", "latent_fit", "fit_gn"))
                             for name in imports))

    def test_snapshot_receipt_and_observation_identity_corruption(self):
        manifest = self.bundle.document("receipt.json")["source_manifest"]
        name = "source_snapshot/" + manifest[0]["path"]
        receipt = copy.deepcopy(self.bundle.document("receipt.json"))
        receipt["source_commit"] = "0" * 40
        observations = self.bundle.payload("observations.npz")
        controls = [{name: self.bundle.payload(name) + b"\n"},
                    {"receipt.json": encoded(receipt)},
                    {"observations.npz": observations[:-1] + bytes([observations[-1] ^ 1])}]
        for overrides in controls:
            with self.subTest(paths=list(overrides)):
                self.assertEqual(self.inspect(overrides)["evidence_status"], "invalid")

    def test_missing_corrupt_duplicate_and_nonfinite_evidence_are_distinct(self):
        controls = [({"latent_gn_calibration1_before_forecast.json": None}, "incomplete"),
                    ({"latent_gn_before_forecast.json": b"{"}, "invalid"),
                    ({"receipt.json": b'{"source_commit": 1, "source_commit": 2}'}, "invalid"),
                    ({"receipt.json": b'{"source_commit": NaN}'}, "invalid")]
        for overrides, expected in controls:
            with self.subTest(expected=expected, paths=list(overrides)):
                self.assertEqual(self.inspect(overrides)["evidence_status"], expected)

    def test_both_starts_minimum_endpoint_shape_and_bounds(self):
        for mutation in ("selection", "shape", "bounds", "start", "both"):
            record = copy.deepcopy(self.gn)
            if mutation == "selection":
                record["selected_attempt"] = 0
            elif mutation == "shape":
                record["vector"] = record["vector"][:-1]
            elif mutation == "bounds":
                record["vector"][-1] = 2.
            elif mutation == "start":
                record["attempts"][1]["initial_vector"][7] += .01
            else:
                record["attempts"].pop()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.check_gn(record)

    def test_fixed_five_weights_are_bitwise_and_calibration_has_twenty_coordinates(self):
        weights = np.asarray(self.gn["vector"][:5])
        record = copy.deepcopy(self.calibration)
        record["fixed_parameters"][0] = float(np.nextafter(weights[0], np.inf))
        with self.assertRaisesRegex(ValueError, "binary64"):
            evidence.check_fit(record, self.protocol, "latent_gn", 1, 32, weights)
        record = copy.deepcopy(self.calibration)
        record["vector"].append(.6)
        with self.assertRaises(ValueError):
            evidence.check_fit(record, self.protocol, "latent_gn", 1, 32, weights)
        with self.assertRaises(ValueError):
            evidence.same_bytes([0.] * 5, [-0., 0., 0., 0., 0.], "signed zero differs")

    def test_gn_cache_row_work_counters_and_completeness(self):
        for mutation in ("last_point", "digest", "counter", "row", "incomplete", "integer"):
            record = copy.deepcopy(self.gn)
            cached = next(entry for entry in record["attempts"][0]["history"] if entry["status"] == "cached")
            if mutation == "last_point":
                cached["vector"][0] += 1e-5
            elif mutation == "digest":
                cached["jacobian_sha256"] = "0" * 64
            elif mutation == "counter":
                cached["counts"]["cache_hits"] += 1
            elif mutation == "row":
                record["attempts"][0]["history"][0]["rows"][0]["tangent_counts"]["local_tangent_steps"] += 1
            elif mutation == "incomplete":
                record["primitive_work_complete"] = False
            else:
                record["attempts"][0]["counts"]["forward_calls"] = float(record["attempts"][0]["counts"]["forward_calls"])
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.check_gn(record)

    def test_qa_products_directions_and_jtr_scalar_identity(self):
        for mutation in ("product", "direction", "gradient", "probe_point"):
            record = copy.deepcopy(self.gn)
            quality = record["gradient_qa"]
            if mutation == "product":
                quality["probes"][0]["analytic"][0] += .01
            elif mutation == "direction":
                quality["probes"][0]["direction"][0] += .01
            elif mutation == "gradient":
                quality["history"][0]["gradient"][0] += .01
            else:
                quality["history"][1]["vector"][0] += .01
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.check_gn(record)

    def test_consistent_qa_rejection_is_valid_scientific_failure(self):
        record = copy.deepcopy(self.gn)
        quality = record["gradient_qa"]
        quality["probes"][0]["analytic"][0] += .1
        for probe in quality["probes"]:
            probe["maximum_error"] = float(np.max(np.abs(np.asarray(probe["analytic"]) - probe["central_difference"])))
        quality.update(status="rejected", maximum_error=max(probe["maximum_error"] for probe in quality["probes"]))
        record["attempts"] = [{"status": "not_run", "initial_vector": attempt["initial_vector"], "history": [],
                               "counts": dict.fromkeys(evidence.GN_COUNTS, 0), "wall_seconds": 0.}
                              for attempt in record["attempts"]]
        record.update(status="rejected", vector=None, counts=quality["counts"].copy(), wall_seconds=quality["wall_seconds"])
        for name in ("selected_attempt", "train_loss"):
            del record[name]
        report = copy.deepcopy(self.bundle.document("latent_gn_report.json"))
        report = {name: value for name, value in report.items() if name in ("exclusive_seconds", "inclusive_seconds")}
        report.update(status="rejected", endpoint_pass=False, error="Recorded QA-rejection control",
                      fit_counts=record["counts"], fit_seconds=record["wall_seconds"])
        overrides = {"latent_gn_before_forecast.json": encoded(record)}
        overrides.update({f"latent_gn_calibration{index}_before_forecast.json": None for index in range(2)})
        overrides.update({f"latent_gn_{split}_forecast.npz": None for split in ("train", "new")})
        self.altered_report(report, overrides)
        analysis = self.inspect(overrides)
        self.assertEqual(analysis["evidence_status"], "valid", analysis["issues"])
        self.assertFalse(analysis["arms"]["latent_gn"]["scientific_gate_pass"])
        self.assertEqual(analysis["arms"]["latent_gn"]["failure_phase"], "fit")
        self.assertEqual(analysis["arms"]["latent_gn"]["counts"], quality["counts"])

    def test_forward_failure_preserves_completed_rows_and_unknown_work(self):
        record = copy.deepcopy(self.gn)
        original = record["attempts"][0]
        entry = copy.deepcopy(original["history"][0])
        entry = {name: value for name, value in entry.items() if name not in
                 ("loss", "gradient", "jacobian_shape", "jacobian_sha256")}
        entry.update(status="rejected", error="Injected forward failure", partial_trace={"row": 1})
        entry["rows"] = [entry["rows"][0], {"row": 1, "phase": "forward", "error": "Injected forward failure", "partial_trace": None}]
        counts = dict.fromkeys(evidence.GN_COUNTS, 0)
        counts.update(evaluation_requests=1, paired_evaluations=1, forward_calls=2, forward_trajectories=1,
                      block_jacobian_calls=1, block_jacobian_trajectories=1, incomplete_work_calls=1,
                      scalar_qvi_solves=144, finite_cell_steps=144, batched_cell_steps=144, local_tangent_steps=3600,
                      scalar_root_iterations=entry["rows"][0]["forward_counts"]["scalar_root_iterations"])
        entry["counts"] = counts
        record["attempts"][0] = {"status": "rejected", "initial_vector": original["initial_vector"],
                                 "counts": dict(counts, optimizer_calls=1), "history": [entry],
                                 "wall_seconds": entry["wall_seconds"], "error": entry["error"], "partial_trace": entry["partial_trace"]}
        record["counts"] = evidence.sum_counts([record["gradient_qa"]["counts"], *[attempt["counts"] for attempt in record["attempts"]]])
        record["primitive_work_complete"] = False
        self.assertFalse(self.check_gn(record)["primitive_work_complete"])
        record["primitive_work_complete"] = True
        with self.assertRaisesRegex(ValueError, "completeness"):
            self.check_gn(record)

    def test_tiny_selected_loss_is_recomputed_with_strict_normalization(self):
        record = copy.deepcopy(self.gn)
        selected = record["attempts"][record["selected_attempt"]]
        record["train_loss"] *= 1.1
        selected["train_loss"] *= 1.1
        for entry in selected["history"]:
            if entry["vector"] == selected["vector"]:
                entry["loss"] *= 1.1
        self.check_gn(record)
        analysis = self.inspect({"latent_gn_before_forecast.json": encoded(record)})
        self.assertEqual(analysis["evidence_status"], "invalid")
        self.assertIn("raw training prefix", analysis["issues"][0])

    def test_forecast_corruption_and_consistent_gate_failure_are_distinct(self):
        arrays = self.bundle.arrays("latent_gn_train_forecast.npz")
        arrays["prediction"][0, -1, 0] += .001
        overrides = {"latent_gn_train_forecast.npz": packed(arrays)}
        corrupted = self.inspect(overrides)
        self.assertEqual(corrupted["evidence_status"], "invalid")
        self.assertIn("forecast metric", corrupted["issues"][0])
        report = copy.deepcopy(self.bundle.document("latent_gn_report.json"))
        target = self.bundle.arrays("observations.npz")["train_target"]
        report["train_future"]["forecast_rmse"] = float(np.sqrt(np.mean((arrays["prediction"][:, 48:] - target[:, 48:]) ** 2)))
        report["endpoint_pass"] = False
        self.altered_report(report, overrides)
        complete_failure = self.inspect(overrides)
        self.assertEqual(complete_failure["evidence_status"], "valid", complete_failure["issues"])
        self.assertFalse(complete_failure["arms"]["latent_gn"]["scientific_gate_pass"])

    def test_latent_decode_mass_and_legacy_counters(self):
        for field in ("x0", "b0", "mass"):
            arrays = self.bundle.arrays("latent_gn_new_forecast.npz")
            arrays[field].flat[0] += .001
            with self.subTest(field=field):
                analysis = self.inspect({"latent_gn_new_forecast.npz": packed(arrays)})
                self.assertEqual(analysis["evidence_status"], "invalid")
        record = copy.deepcopy(self.bundle.document("latent_bp_before_forecast.json"))
        record["counts"]["scalar_qvi_solves"] += 1
        self.assertEqual(self.inspect({"latent_bp_before_forecast.json": encoded(record)})["evidence_status"], "invalid")

    def test_process_cost_addition_and_no_duplicate_admission(self):
        aggregate = copy.deepcopy(self.bundle.document("result.json"))
        aggregate["process_wall_seconds_before_final_save"] = 0.
        analysis = self.inspect({"result.json": encoded(aggregate)})
        self.assertEqual(analysis["evidence_status"], "invalid")
        self.assertIn("process time", analysis["issues"][0])
        self.assertEqual(evidence.inspect_cases([self.directory, self.directory])["evidence_status"], "invalid")
        self.assertEqual(evidence.inspect_cases([])["evidence_status"], "incomplete")


if __name__ == "__main__":
    unittest.main(verbosity=2)
