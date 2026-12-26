"""Adapter-only synthetic spies, real template setup, and no qualification fits."""

import copy
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "qvi_dynamic_v1"), str(HERE.parent / "qvi_unknown_state_v1")]
import run_forecast as legacy
import run_training as training
import fit_gn as fitting
import qualify_saved as adapter


def synthetic_protocol():
    protocol = json.loads((HERE / "HOLDOUT_PROTOCOL.json").read_text())
    protocol.update(qualification_seeds=[45125], train_prefix_steps=2, train_forecast_steps=3,
                    calibration_steps=3, new_forecast_steps=2)
    return protocol


def synthetic_prediction(inputs):
    return np.column_stack((.01 + .005 * inputs[:, 0], .02 + .003 * inputs[:, 1]))


def synthetic_arrays(protocol):
    arrays = {}
    for split, count, prefix, suffix in (
            ("train", 3, protocol["train_prefix_steps"], protocol["train_forecast_steps"]),
            ("new", 2, protocol["calibration_steps"], protocol["new_forecast_steps"])):
        horizon = prefix + suffix
        inputs = np.arange(count * horizon * 3, dtype=float).reshape(count, horizon, 3) / 100.
        states = []
        for row_index in range(count):
            blocks = [np.arange(1 + row_index, size + 1 + row_index, dtype=float) for size in (6, 7, 8)]
            states.append(np.concatenate([block / block.sum() for block in blocks]))
        initial = np.stack(states)
        boundary = np.tile([.43, .57, .71], (count, 1))
        target = np.stack([synthetic_prediction(row) for row in inputs])
        values = {"u": inputs, "target": target, "x0": initial, "b0": boundary,
                  "teacher_x": np.repeat(initial[:, None, :], horizon + 1, axis=1),
                  "teacher_b": np.repeat(boundary[:, None, :], horizon + 1, axis=1),
                  "teacher_e": np.concatenate([np.full((count, horizon, 1), .03), target], axis=2),
                  "normalized_noise": np.cos(np.arange(count * prefix * 2, dtype=float).reshape(count, prefix, 2))}
        arrays.update({split + "_" + name: value for name, value in values.items()})
    return arrays


def pack_arrays(arrays):
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    payload = buffer.getvalue()
    return payload, hashlib.sha256(payload).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


class AdapterSpies:
    def __init__(self, testcase, protocol, directory, reject_fit=None, fail_save=None, fail_forecast=False):
        self.testcase, self.protocol, self.directory = testcase, protocol, directory
        self.reject_fit, self.fail_save, self.fail_forecast = reject_fit, fail_save, fail_forecast
        self.fit_calls, self.fit_records, self.prediction_calls, self.events = [], [], [], []
        self.original_save = legacy.save_json
        self.latent = SimpleNamespace(counters=fitting.latent.counters, predict=Mock(side_effect=self.predict))
        self.fitting = SimpleNamespace(FIT_FIELDS=fitting.FIT_FIELDS, latent=self.latent, fit=Mock(side_effect=self.fit))
        self.legacy = SimpleNamespace(observed_rows=legacy.observed_rows, forecast=legacy.forecast, save_json=self.save)

    def save(self, path, value):
        self.events.append(("save", path.name))
        if path.name == self.fail_save:
            raise OSError("Synthetic evidence persistence failure")
        self.original_save(path, value)

    def fit(self, supplied_training, template, rows, mode, settings, fixed_parameters=None):
        started = time.perf_counter()
        call_index = len(self.fit_calls)
        self.events.append(("fit", call_index))
        self.testcase.assertIs(supplied_training, training)
        self.testcase.assertEqual(mode, "latent")
        self.testcase.assertEqual(set(settings), set(fitting.FIT_FIELDS))
        self.testcase.assertEqual(len(rows), 3 if call_index == 0 else 1)
        prefix = self.protocol["train_prefix_steps"] if call_index == 0 else self.protocol["calibration_steps"]
        for row in rows:
            self.testcase.assertEqual(set(row), {"u", "target"})
            self.testcase.assertEqual(row["u"].shape, (prefix, 3))
            self.testcase.assertEqual(row["target"].shape, (prefix, 2))
        if call_index:
            np.testing.assert_array_equal(fixed_parameters, self.fit_records[0]["vector"][:5])
            self.testcase.assertFalse(np.shares_memory(fixed_parameters, self.fit_records[0]["vector"]))
        else:
            self.testcase.assertIsNone(fixed_parameters)
        self.fit_calls.append({"rows": copy.deepcopy(rows), "settings": copy.deepcopy(settings),
                               "fixed": None if fixed_parameters is None else fixed_parameters.copy(),
                               "fixed_object": fixed_parameters})
        prefix_mean = float(np.mean([row["target"].mean() for row in rows]))
        local = [np.r_[np.zeros(18), .45 + .01 * row_index + prefix_mean, .65 - .01 * row_index]
                 for row_index in range(len(rows))]
        weights = np.array([.71 + prefix_mean, .81, .61, .41, .51])
        vector = np.concatenate(([weights] if call_index == 0 else []) + local)
        counts = fitting.counters(training)
        counts.update(forward_trajectories=2 * len(rows), forward_calls=2 * len(rows),
                      scalar_qvi_solves=6 * len(rows) * prefix, scalar_root_iterations=42 * len(rows) * prefix,
                      finite_cell_steps=6 * len(rows) * prefix, batched_cell_steps=6 * len(rows) * prefix,
                      local_tangent_steps=6 * len(rows) * prefix * (25 if call_index == 0 else 20),
                      paired_evaluations=2, optimizer_calls=2)
        rejected = call_index == self.reject_fit
        record = {"status": "rejected" if rejected else "candidate", "mode": mode, "counts": counts,
                  "fixed_parameters": None if fixed_parameters is None else fixed_parameters.copy(),
                  "vector": None if rejected else vector, "train_loss": None if rejected else 1. + prefix_mean,
                  "attempts": [{"status": "rejected" if rejected else "candidate", "train_loss": 2. + prefix_mean},
                               {"status": "rejected" if rejected else "candidate", "train_loss": 1. + prefix_mean}],
                  "selected_attempt": None if rejected else 1,
                  "wall_seconds": time.perf_counter() - started, "fixture_spy": True}
        self.fit_records.append(record)
        return record

    def predict(self, supplied_training, template, vector, rows, mode, counts, fixed_parameters=None):
        split = "train" if len(rows) == 3 else "new"
        self.events.append(("predict", split))
        self.testcase.assertEqual(len(self.fit_records), 3)
        for name in ("latent_gn_before_forecast.json", "latent_gn_calibration0_before_forecast.json",
                     "latent_gn_calibration1_before_forecast.json"):
            self.testcase.assertEqual(read_json(self.directory / name)["status"], "candidate")
        expected = self.fit_records[0]["vector"] if split == "train" else np.concatenate([record["vector"] for record in self.fit_records[1:]])
        np.testing.assert_array_equal(vector, expected)
        self.testcase.assertEqual(len(vector), 65 if split == "train" else 40)
        if split == "new":
            np.testing.assert_array_equal(fixed_parameters, self.fit_records[0]["vector"][:5])
        else:
            self.testcase.assertIsNone(fixed_parameters)
        self.prediction_calls.append({"split": split, "vector": vector.copy(), "fixed": fixed_parameters})
        outputs = []
        for row_index, row in enumerate(rows):
            self.testcase.assertEqual(set(row), {"u"})
            if self.fail_forecast and row_index == 1:
                failure = ValueError("Synthetic forecast failure after one completed trajectory")
                failure.partial_trace = {"completed_rows": 1, "inner_work": "unknown", "fixture_spy": True}
                raise failure
            horizon = len(row["u"])
            counts["forward_trajectories"] += 1
            counts["scalar_qvi_solves"] += 3 * horizon
            counts["scalar_root_iterations"] += 21 * horizon
            counts["finite_cell_steps"] += 3 * horizon
            offset = (5 if fixed_parameters is None else 0) + 20 * row_index
            initial = np.concatenate([np.full(size, 1 / size) for size in (6, 7, 8)])
            outputs.append({"prediction": synthetic_prediction(row["u"]), "mass": np.ones((horizon + 1, 3)),
                            "x0": initial, "b0": np.r_[vector[offset + 18:offset + 20], .6]})
        return outputs


class QualifySavedTests(unittest.TestCase):
    metrics = {"actual_qualification_fits": 0, "experimental_rng_calls": 0, "fit_core_calls": 0}

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hcsn-holdout-adapter-fixture-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.protocol = synthetic_protocol()
        self.arrays = synthetic_arrays(self.protocol)

    @classmethod
    def tearDownClass(cls):
        print("HOLDOUT_ADAPTER_SYNTHETIC_METRICS " + json.dumps(cls.metrics, sort_keys=True, allow_nan=False))

    def run_fixture(self, name, arrays=None, level=1, **spies_options):
        directory = self.root / name
        directory.mkdir()
        spies = AdapterSpies(self, self.protocol, directory, **spies_options)
        payload, digest = pack_arrays(self.arrays if arrays is None else arrays)
        with patch.object(fitting, "fit", side_effect=AssertionError("No real GN fit")), patch.object(
                fitting, "least_squares", side_effect=AssertionError("No optimizer")), patch.object(
                np.random, "default_rng", side_effect=AssertionError("No experimental RNG")):
            result = adapter.run_case(training, spies.fitting, spies.legacy, self.protocol, 45125, level,
                                      payload, digest, directory, .125)
        return result, spies, directory, payload

    def test_admission_rejects_bad_bytes_arrays_and_cases_before_setup_or_fit(self):
        payload, digest = pack_arrays(self.arrays)
        cases = [(payload, "0" * 64), (payload, "invalid"), (bytearray(payload), digest)]
        for mode in ("missing", "extra", "shape", "dtype", "nonfinite", "object"):
            arrays = copy.deepcopy(self.arrays)
            if mode == "missing":
                del arrays["train_teacher_e"]
            elif mode == "extra":
                arrays["extra"] = np.zeros(1)
            elif mode == "shape":
                arrays["new_target"] = arrays["new_target"][:, :-1]
            elif mode == "dtype":
                arrays["train_u"] = arrays["train_u"].astype(np.float32)
            elif mode == "nonfinite":
                arrays["train_normalized_noise"][0, 0, 0] = np.nan
            else:
                arrays["train_b0"] = arrays["train_b0"].astype(object)
            cases.append(pack_arrays(arrays))
        damaged = payload[:len(payload) // 2]
        cases.append((damaged, hashlib.sha256(damaged).hexdigest()))
        bad_cases = [(45125, 1, .125, self.protocol, raw, expected) for raw, expected in cases]
        bad_cases += [(seed, level, startup, protocol, payload, digest) for seed, level, startup, protocol in (
            (True, 1, .125, self.protocol), (45126, 1, .125, self.protocol), (45125, True, .125, self.protocol),
            (45125, 3, .125, self.protocol), (45125, 1, np.nan, self.protocol), (45125, 1, -1., self.protocol),
            (45125, 1, .125, {**self.protocol, "arms": ["other"]}))]
        for case_index, (seed, level, startup, protocol, raw, expected) in enumerate(bad_cases):
            directory = self.root / str(case_index)
            directory.mkdir()
            spies = AdapterSpies(self, protocol, directory)
            with patch.object(training, "configuration") as configure:
                with self.assertRaises((ValueError, TypeError, EOFError, zipfile.BadZipFile)):
                    adapter.run_case(training, spies.fitting, spies.legacy, protocol, seed, level, raw, expected, directory, startup)
                configure.assert_not_called()
            spies.fitting.fit.assert_not_called()
            self.assertEqual(list(directory.iterdir()), [])
        self.metrics["pre_fit_rejection_cases"] = len(bad_cases)

    def test_real_template_counts_restore_and_successful_prefix_only_workflow(self):
        layer, unused_core = training.model.modules()
        reference = layer.reference()
        original = reference.boundary
        root_iterations = []
        def observed_boundary(*positional, **keywords):
            answer = original(*positional, **keywords)
            root_iterations.append(answer["iterations"])
            return answer
        with patch.object(reference, "boundary", side_effect=observed_boundary) as root_spy:
            result, spies, directory, payload = self.run_fixture("successful", level=2)
            self.assertIs(reference.boundary, root_spy)
        self.assertIs(reference.boundary, original)
        report = result["methods"]["latent_gn"]
        self.assertEqual(report["status"], "candidate")
        self.assertTrue(report["endpoint_pass"])
        self.assertEqual(result["common_setup_counts"], {"scalar_qvi_calls": 3, "scalar_qvi_solves": 3,
            "scalar_root_iterations": sum(root_iterations), "incomplete_work_calls": 0})
        self.assertEqual(len(root_iterations), 3)
        self.assertEqual((directory / "observations.npz").read_bytes(), payload)
        receipt = read_json(directory / "input_receipt.json")
        self.assertEqual(receipt["observations_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(receipt["template_setup_counts"], result["common_setup_counts"])
        for call_index, call in enumerate(spies.fit_calls):
            split, row_index = ("train", None) if call_index == 0 else ("new", call_index - 1)
            prefix = self.protocol["train_prefix_steps"] if call_index == 0 else self.protocol["calibration_steps"]
            target = self.arrays[split + "_target"][:, :prefix] + 1e-4 * self.arrays[split + "_normalized_noise"]
            expected = target if row_index is None else target[row_index:row_index + 1]
            np.testing.assert_array_equal(np.stack([row["target"] for row in call["rows"]]), expected)
        self.assertIsNot(spies.fit_calls[1]["fixed_object"], spies.fit_calls[2]["fixed_object"])
        first_prediction = next(index for index, event in enumerate(spies.events) if event[0] == "predict")
        self.assertEqual(sum(event[0] == "fit" for event in spies.events[:first_prediction]), 3)
        self.assertEqual(report["fit_counts"], spies.fit_records[0]["counts"])
        self.assertEqual([entry["counts"] for entry in report["calibrations"]], [entry["counts"] for entry in spies.fit_records[1:]])
        self.assertEqual([report[split + "_future"]["counts"]["scalar_qvi_solves"] for split in ("train", "new")], [45, 30])
        self.assertAlmostEqual(report["inclusive_seconds"], result["common_seconds_per_arm"] + report["exclusive_seconds"], places=12)
        self.assertGreaterEqual(report["standalone_through_arm_report_seconds"], report["inclusive_seconds"])
        self.assertGreaterEqual(result["process_wall_seconds_before_final_save"], report["standalone_through_arm_report_seconds"])
        self.assertEqual(read_json(directory / "result.json"), legacy.serial(result))
        detailed = read_json(directory / "latent_gn_report.json")
        for name, value in detailed.items():
            self.assertEqual(value, legacy.serial(report[name]))
        self.metrics["real_template"] = {"qvi_calls": 3, "root_iterations": sum(root_iterations), "reference_restored": True}
        self.metrics["success_spy_dimensions"] = [len(record["vector"]) for record in spies.fit_records]

    def test_future_labels_do_not_change_any_selected_vector(self):
        first, first_spies, first_directory, unused_payload = self.run_fixture("original")
        altered = copy.deepcopy(self.arrays)
        for split, prefix in (("train", self.protocol["train_prefix_steps"]), ("new", self.protocol["calibration_steps"])):
            altered[split + "_target"][:, prefix:] += 10.
            altered[split + "_teacher_e"][:, prefix:, 1:] += 10.
        second, second_spies, second_directory, unused_payload = self.run_fixture("future_changed", altered)
        self.assertTrue(first["methods"]["latent_gn"]["endpoint_pass"])
        self.assertFalse(second["methods"]["latent_gn"]["endpoint_pass"])
        self.assertEqual(second["methods"]["latent_gn"]["status"], "candidate")
        for original_record, changed_record in zip(first_spies.fit_records, second_spies.fit_records):
            np.testing.assert_array_equal(original_record["vector"], changed_record["vector"])
            self.assertEqual(original_record["train_loss"], changed_record["train_loss"])
            self.assertEqual(original_record["selected_attempt"], changed_record["selected_attempt"])
        self.assertEqual(len(second_spies.fit_calls), 3)
        self.metrics["future_label_perturbation_preserved_three_selections"] = True

    def test_recorded_fit_and_each_calibration_rejection_preserve_known_counts(self):
        for rejected_call in range(3):
            result, spies, directory, unused_payload = self.run_fixture("rejection" + str(rejected_call), reject_fit=rejected_call)
            report = result["methods"]["latent_gn"]
            self.assertEqual(report["status"], "rejected")
            self.assertFalse(report["endpoint_pass"])
            self.assertEqual(len(spies.fit_calls), rejected_call + 1)
            self.assertEqual(report["fit_counts"], spies.fit_records[0]["counts"])
            self.assertEqual(spies.prediction_calls, [])
            if rejected_call:
                self.assertEqual(len(report["calibrations"]), rejected_call)
                self.assertEqual(report["calibrations"][-1]["counts"], spies.fit_records[-1]["counts"])
            name = "latent_gn_before_forecast.json" if rejected_call == 0 else f"latent_gn_calibration{rejected_call - 1}_before_forecast.json"
            self.assertEqual(read_json(directory / name)["status"], "rejected")
            self.assertEqual(read_json(directory / "result.json"), legacy.serial(result))

    def test_partial_forecast_and_detail_persistence_failures_keep_prior_work(self):
        result, spies, directory, unused_payload = self.run_fixture("forecast_failure", fail_forecast=True)
        report = result["methods"]["latent_gn"]
        self.assertEqual(report["status"], "rejected")
        self.assertEqual(report["train_future"]["counts"]["forward_trajectories"], 1)
        self.assertEqual(report["train_future"]["counts"]["scalar_qvi_solves"], 15)
        self.assertEqual(report["partial_trace"]["inner_work"], "unknown")
        self.assertNotIn("new_future", report)
        self.assertFalse((directory / "latent_gn_train_forecast.npz").exists())
        self.assertEqual(len(spies.fit_records), 3)
        for case_index, name in enumerate(("latent_gn_before_forecast.json", "latent_gn_calibration0_before_forecast.json")):
            result, spies, directory, unused_payload = self.run_fixture("save_failure" + str(case_index), fail_save=name)
            report = result["methods"]["latent_gn"]
            self.assertEqual(report["status"], "rejected")
            self.assertIn("OSError", report["error"])
            self.assertEqual(report["fit_counts"], spies.fit_records[0]["counts"])
            if case_index:
                self.assertEqual(report["calibrations"][0]["counts"], spies.fit_records[1]["counts"])
            self.assertFalse((directory / name).exists())
            self.assertEqual(spies.prediction_calls, [])
            self.assertTrue((directory / "result.json").exists())

    def test_setup_failure_and_failure_record_error_restore_the_original_callable(self):
        layer, unused_core = training.model.modules()
        reference = layer.reference()
        original = reference.boundary
        for persistence_failure in (False, True):
            directory = self.root / ("setup_failure" + str(persistence_failure))
            directory.mkdir()
            spies = AdapterSpies(self, self.protocol, directory, fail_save="setup_failure.json" if persistence_failure else None)
            payload, digest = pack_arrays(self.arrays)
            iterations = []
            def failing_boundary(*positional, **keywords):
                if iterations:
                    raise ValueError("Synthetic second template root failure")
                answer = original(*positional, **keywords)
                iterations.append(answer["iterations"])
                return answer
            with patch.object(reference, "boundary", side_effect=failing_boundary) as root_spy:
                with self.assertRaises((ValueError, OSError)):
                    adapter.run_case(training, spies.fitting, spies.legacy, self.protocol, 45125, 1, payload, digest, directory, .125)
                self.assertIs(reference.boundary, root_spy)
            self.assertIs(reference.boundary, original)
            spies.fitting.fit.assert_not_called()
            if not persistence_failure:
                failure = read_json(directory / "setup_failure.json")
                self.assertEqual(failure["counts"], {"scalar_qvi_calls": 2, "scalar_qvi_solves": 1,
                    "scalar_root_iterations": sum(iterations), "incomplete_work_calls": 1})

    def test_existing_observation_evidence_is_never_overwritten(self):
        directory = self.root / "existing"
        directory.mkdir()
        sentinel = b"existing evidence"
        (directory / "observations.npz").write_bytes(sentinel)
        spies = AdapterSpies(self, self.protocol, directory)
        payload, digest = pack_arrays(self.arrays)
        with patch.object(training, "configuration") as configure, self.assertRaises(FileExistsError):
            adapter.run_case(training, spies.fitting, spies.legacy, self.protocol, 45125, 1, payload, digest, directory, .125)
        configure.assert_not_called()
        spies.fitting.fit.assert_not_called()
        self.assertEqual((directory / "observations.npz").read_bytes(), sentinel)

    def test_standalone_time_includes_work_between_common_and_arm_clocks(self):
        clock = {"now": 0., "after_receipt": False, "arm_report_end": None}
        class DelayedProtocol(dict):
            def __getitem__(self, key):
                if key == "noise_standard_deviations" and clock["after_receipt"]:
                    clock["now"] += 7.
                    clock["after_receipt"] = False
                return super().__getitem__(key)
        protocol = DelayedProtocol(self.protocol)
        directory = self.root / "clock_gap"
        directory.mkdir()
        spies = AdapterSpies(self, protocol, directory)
        def observed_save(path, value):
            spies.save(path, value)
            if path.name == "input_receipt.json":
                clock["after_receipt"] = True
            elif path.name == "latent_gn_report.json":
                clock["arm_report_end"] = clock["now"]
        spies.legacy.save_json = observed_save
        payload, digest = pack_arrays(self.arrays)
        with patch.object(adapter, "time", SimpleNamespace(perf_counter=lambda: clock["now"])):
            result = adapter.run_case(training, spies.fitting, spies.legacy, protocol, 45125, 1, payload, digest, directory, .125)
        expected = .125 + clock["arm_report_end"]
        actual = result["methods"]["latent_gn"]["standalone_through_arm_report_seconds"]
        self.metrics["standalone_clock"] = {"expected_seconds": expected, "reported_seconds": actual}
        self.assertEqual(clock["arm_report_end"], 7.)
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
