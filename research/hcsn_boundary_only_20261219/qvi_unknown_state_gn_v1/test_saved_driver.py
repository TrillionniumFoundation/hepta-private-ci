"""Regression checks for byte binding, failure accounting and setup costs."""

import copy
import hashlib
import io
import importlib
import json
from pathlib import Path
import tempfile
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np

import run_saved_development as driver


class SavedDriverTests(unittest.TestCase):
    def exercise(self, failed_stage=None, replace_source=False, actual_template=False):
        protocol = json.loads((driver.HERE / "DEVELOPMENT_PROTOCOL.json").read_text())
        stream = io.BytesIO()
        arrays = {}
        for split, count in (("train", 3), ("new", 2)):
            arrays[split + "_u"] = np.zeros((count, 2, 3))
            arrays[split + "_target"] = np.zeros((count, 2, 2))
            arrays[split + "_x0"] = np.zeros((count, 21))
            arrays[split + "_b0"] = np.full((count, 3), .6)
            arrays[split + "_normalized_noise"] = np.zeros((count, 2, 2))
        np.savez(stream, **arrays)
        payload = stream.getvalue()
        protocol.update(observations_sha256=hashlib.sha256(payload).hexdigest(), observations_bytes=len(payload),
                        train_prefix_steps=1, calibration_steps=1)
        saved, events, fit_calls = {}, [], []

        def boundary(*arguments, **keywords):
            events.append("boundary")
            return {"iterations": 7}

        reference = SimpleNamespace(boundary=boundary)
        layer = SimpleNamespace(reference=lambda: reference)

        def configuration():
            events.append("configuration")
            for cell_index in range(3):
                reference.boundary(cell_index, 0.)
            return {"synthetic": True}

        training = SimpleNamespace(configuration=configuration, model=SimpleNamespace(modules=lambda: (layer, None)))
        if actual_template:
            with mock.patch.object(sys, "path", [str(driver.HERE.parent / "qvi_dynamic_v1"), *sys.path]):
                training = importlib.import_module("run_training")
            layer, _ = training.model.modules()
            reference = layer.reference()
            boundary = reference.boundary

        def fit(training_module, template, data, mode, settings, fixed_parameters=None):
            fit_calls.append(fixed_parameters)
            return {"status": "candidate", "counts": {"forward_trajectories": 11}, "wall_seconds": .25,
                    "vector": np.zeros(65 if fixed_parameters is None else 20)}

        fitting = SimpleNamespace(FIT_FIELDS={"optimizer"}, fit=fit, counters=lambda module: {"forward_trajectories": 0})

        def save_json(path, value):
            if failed_stage == "training" and path.name.endswith("_before_forecast.json") and "calibration" not in path.name:
                raise OSError("Synthetic training record failure")
            if failed_stage == "calibration" and "calibration0_before_forecast" in path.name:
                raise OSError("Synthetic calibration record failure")
            events.append("save:" + path.name)
            saved[path.name] = copy.deepcopy(value)

        def observed_rows(raw, noise, scale, prefix, mode):
            return [{"u": row["u"][:prefix], "target": row["target"][:prefix]} for row in raw]

        def forecast(*arguments):
            events.append("forecast")
            arguments[-1].update(forecast_rmse=0., mass_error=0.)

        runner = SimpleNamespace(save_json=save_json, observed_rows=observed_rows, forecast=forecast,
                                 serial=lambda value: value)
        with tempfile.TemporaryDirectory(dir=driver.HERE, prefix="development_driver_test_") as directory:
            observations = Path(directory) / "input.npz"
            observations.write_bytes(payload)
            output = Path(directory) / "output"

            def admit(commit, published_ref, destination):
                destination.mkdir()
                return training, fitting, runner, fitting, protocol, [], commit

            original_read = Path.read_bytes

            def read_payload(path):
                value = original_read(path)
                if replace_source and path == observations:
                    path.write_bytes(b"Changed after the verified read")
                return value

            arguments = SimpleNamespace(output=output, observations=observations, source_commit="a" * 40,
                                        published_ref="refs/remotes/synthetic", level=0, provider="synthetic unit fixture")
            with mock.patch.object(driver, "admit_sources", side_effect=admit), mock.patch.object(Path, "read_bytes", read_payload), mock.patch("builtins.print"):
                result = driver.run(arguments)
            self.assertEqual(original_read(output / "observations.npz"), payload)
            self.assertIs(reference.boundary, boundary)
        return result, saved, events, fit_calls

    def test_verified_bytes_survive_original_path_replacement(self):
        result, saved, events, calls = self.exercise(replace_source=True)
        self.assertTrue(all(report["endpoint_pass"] for report in result["methods"].values()))
        self.assertEqual(len(calls), 6)
        self.assertEqual(saved["receipt.json"]["template_setup_counts"],
                         {"scalar_qvi_calls": 3, "scalar_qvi_solves": 3, "scalar_root_iterations": 21, "incomplete_work_calls": 0})
        self.assertLess(events.index("configuration"), events.index("save:receipt.json"))
        self.assertGreaterEqual(result["common_seconds_per_arm"], result["template_setup_seconds"])
        for name, report in result["methods"].items():
            self.assertGreaterEqual(report["standalone_through_arm_report_seconds"], report["inclusive_seconds"])
            self.assertGreaterEqual(report["arm_report_persistence_seconds"], 0.)
            self.assertNotIn("arm_report_persistence_seconds", saved[name + "_report.json"])

    def test_training_persistence_failure_retains_completed_work(self):
        result, _, events, calls = self.exercise(failed_stage="training")
        self.assertEqual(len(calls), 2)
        self.assertNotIn("forecast", events)
        for report in result["methods"].values():
            self.assertEqual((report["status"], report["fit_counts"], report["fit_seconds"]),
                             ("rejected", {"forward_trajectories": 11}, .25))

    def test_calibration_persistence_failure_retains_completed_work(self):
        result, _, events, calls = self.exercise(failed_stage="calibration")
        self.assertEqual(len(calls), 4)
        self.assertNotIn("forecast", events)
        for report in result["methods"].values():
            self.assertEqual(report["status"], "rejected")
            self.assertEqual(report["calibrations"], [{"trajectory": 0, "status": "candidate",
                "counts": {"forward_trajectories": 11}, "wall_seconds": .25}])

    def test_actual_template_roundtrip_roots_are_counted(self):
        result, saved, _, _ = self.exercise(actual_template=True)
        counts = saved["receipt.json"]["template_setup_counts"]
        self.assertEqual(counts["scalar_qvi_calls"], 3)
        self.assertEqual(counts["scalar_qvi_solves"], 3)
        self.assertGreater(counts["scalar_root_iterations"], 0)
        self.assertEqual(counts["incomplete_work_calls"], 0)
        self.assertEqual(counts, result["common_setup_counts"])


if __name__ == "__main__":
    unittest.main()
