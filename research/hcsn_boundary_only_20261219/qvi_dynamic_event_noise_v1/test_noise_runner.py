"""Endpoint accounting checks independent of expensive trajectory fitting."""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

import run_noise_stress as runner


class NoiseRunnerTests(unittest.TestCase):
    def test_quality_failure_suppresses_time_ratio(self):
        cases = []
        for seed in (1, 2):
            methods = {name: {"endpoint_pass": True, "inclusive_seconds": 2.0,
                              "rmse": 0.0, "parameter_max_error": 0.0}
                       for name in runner.PROTOCOL["methods"]}
            methods["bp"]["inclusive_seconds"] = 10.0
            methods["prefix"]["endpoint_pass"] = seed == 1
            cases.append({"noise_std": 0.0, "methods": methods})
        rows = [row for row in runner.summary(cases) if row["noise_std"] == 0.0]
        self.assertIsNone(rows[0]["matched_quality_time_ratio"])
        self.assertEqual(rows[0]["endpoint_passes"], 1)
        self.assertEqual(rows[1]["matched_quality_time_ratio"], 5.0)
        self.assertIsNone(next(row for row in rows if row["method"] == "bp")["matched_quality_time_ratio"])

    def test_persistence_is_create_only_and_rejects_nonfinite_json(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "result.json"
            runner.save_json(path, {"parameters": np.array([0.1, 0.2])})
            self.assertEqual(json.loads(path.read_text()), {"parameters": [0.1, 0.2]})
            with self.assertRaises(FileExistsError):
                runner.save_json(path, {})
            with self.assertRaises(ValueError):
                runner.save_json(Path(temporary) / "invalid.json", {"value": np.nan})

    def test_source_commit_refuses_implicit_or_malformed_ref(self):
        for reference in ("HEAD", "main", "a" * 39, "z" * 40):
            with self.assertRaises(ValueError):
                runner.load_sources(reference)

    def test_forward_initialization_is_charged_and_training_only(self):
        data = [{"u": "input", "x0": "state", "b0": "boundary", "target": "train"}]
        parameters = np.array([0.4, 0.5, 0.6, 0.7, 0.8])
        initialization = {"status": "candidate", "parameters": parameters, "counts": {"identifier_calls": 1}}
        solver = SimpleNamespace(fit_forward=Mock(return_value={"status": "candidate", "parameters": parameters,
                                                               "counts": {"model_reverse_calls": 0}}))
        with patch.object(runner, "fit_direct", return_value=initialization):
            result = runner.fit_method(None, None, None, solver, {}, data, "prefix_forward", 1e-5, runner.PROTOCOL)
        arguments = solver.fit_forward.call_args.args
        self.assertIs(arguments[2], data)
        np.testing.assert_array_equal(arguments[3][0], parameters)
        self.assertEqual(result["counts"]["prefix"]["identifier_calls"], 1)
        self.assertEqual(result["counts"]["forward"]["model_reverse_calls"], 0)

    def test_prefix_rejection_never_falls_back_to_forward_or_bp(self):
        solver = SimpleNamespace(fit_forward=Mock())
        with patch.object(runner, "fit_direct", return_value={"status": "rejected", "counts": {}}), \
                patch.object(runner, "fit_bp") as bp:
            result = runner.fit_method(None, None, None, solver, {}, [], "prefix_forward", 1e-5, runner.PROTOCOL)
        self.assertEqual(result["status"], "rejected")
        solver.fit_forward.assert_not_called()
        bp.assert_not_called()

    def test_unknown_method_cannot_silently_become_prefix(self):
        with self.assertRaises(ValueError):
            runner.fit_method(None, None, None, None, {}, [], "mistyped", 0., runner.PROTOCOL)

    def test_replay_error_keeps_completed_counts_and_partial_trace(self):
        error = ValueError("synthetic heldout domain failure")
        error.partial_trace = {"completed_steps": 3}
        counts = {"forward_trajectories": 2}
        def objective(_template, _parameters, _data, observed):
            observed.update(counts)
            raise error
        training = SimpleNamespace(counters=lambda: {}, objective=objective)
        with self.assertRaises(ValueError) as caught:
            runner.evaluate(training, {}, [], [], 0., runner.PROTOCOL)
        self.assertEqual(caught.exception.replay_counts, counts)
        self.assertEqual(caught.exception.partial_trace, {"completed_steps": 3})

    def test_generation_failure_is_persisted_without_fitting(self):
        error = ValueError("synthetic generator failure")
        error.partial_trace = {"completed_steps": 2}
        training = SimpleNamespace(configuration=lambda: {}, with_parameters=lambda *_args: {},
                                   observations=Mock(side_effect=error))
        with tempfile.TemporaryDirectory() as temporary, patch.object(runner, "fit_method") as fitted:
            report = runner.run_case(training, None, None, None, 1, 0, Path(temporary), .1)
            self.assertEqual(json.loads((Path(temporary) / "result.json").read_text())["status"], "generation_failed")
        fitted.assert_not_called()
        self.assertEqual(report["partial_trace"], {"completed_steps": 2})
        self.assertTrue(all(not method["endpoint_pass"] for method in report["methods"].values()))
        self.assertTrue(all(method["inclusive_seconds"] >= .1 for method in report["methods"].values()))

    def test_bp_gradient_check_failure_retains_counts_without_optimizer(self):
        error = ValueError("synthetic gradient evaluation failure")
        error.partial_trace = {"completed_steps": 4}
        def objective(_template, _parameters, _data, counts, _gradient):
            counts["forward_trajectories"] = 2
            raise error
        training = SimpleNamespace(counters=lambda: {}, objective=objective)
        with patch.object(runner, "minimize") as optimizer:
            report = runner.fit_bp(training, {}, [], runner.PROTOCOL)
        optimizer.assert_not_called()
        self.assertEqual(report["code"], "gradient_check_failed")
        self.assertEqual(report["counts"]["forward_trajectories"], 2)
        self.assertEqual(report["partial_trace"], {"completed_steps": 4})


if __name__ == "__main__":
    unittest.main()
