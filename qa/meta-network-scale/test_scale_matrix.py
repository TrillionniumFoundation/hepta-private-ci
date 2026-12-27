import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

MODULE_PATH = pathlib.Path(__file__).with_name("scale_matrix.py")
spec = importlib.util.spec_from_file_location("scale_matrix", MODULE_PATH)
assert spec and spec.loader
scale_matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scale_matrix)


class ScaleMatrixTests(unittest.TestCase):
    def complete_result(self):
        return {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 8,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }

    def test_plan_contains_requested_sizes_arms_and_lifecycle(self):
        plan = scale_matrix.build_plan()
        self.assertEqual(plan["sizes"], [1, 8, 64, 256, 1024, 4096])
        self.assertEqual(plan["arms"], list(scale_matrix.ARMS))
        self.assertEqual(plan["topology_lifecycle"], list(scale_matrix.LIFECYCLE))

    def test_incomplete_result_is_rejected(self):
        errors = scale_matrix.validate_result(
            {
                "schema": "hepta.cell-execution-scale-result.v1",
                "size": 8,
                "arm": "shared_encoder",
                "authority": "qualification_only",
            }
        )
        self.assertIn("evidence must be an object", errors)
        self.assertIn("metrics must be an object", errors)

    def test_complete_result_is_accepted(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 4096,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }
        self.assertEqual(scale_matrix.validate_result(result), [])

    def test_invalid_generation_evidence_cannot_be_hidden_in_metadata(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 1,
            "arm": "no_change",
            "authority": "qualification_only",
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
            "metadata": {"stale_generation_rejection": True},
        }
        result["evidence"]["stale_generation_rejection"] = False
        self.assertIn(
            "evidence.stale_generation_rejection must be true",
            scale_matrix.validate_result(result),
        )

    def test_non_object_result_is_rejected(self):
        for value in [None, True, 1, "result", []]:
            with self.subTest(value=value):
                self.assertEqual(
                    scale_matrix.validate_result(value), ["result must be an object"]
                )

    def test_size_requires_an_integer_cell_count(self):
        for value in [True, False, 1.0, "8", [], None]:
            with self.subTest(value=value):
                result = self.complete_result()
                result["size"] = value
                self.assertEqual(
                    scale_matrix.validate_result(result),
                    ["size must be one of 1, 8, 64, 256, 1024, 4096"],
                )

    def test_metrics_reject_non_numeric_values_and_booleans(self):
        for key in scale_matrix.REQUIRED_METRICS:
            for value in [None, True, False, "0", [], {}]:
                with self.subTest(key=key, value=value):
                    result = self.complete_result()
                    result["metrics"][key] = value
                    self.assertEqual(
                        scale_matrix.validate_result(result),
                        [f"metrics.{key} must be a finite number"],
                    )

    def test_metrics_reject_non_finite_json_numbers(self):
        for key in scale_matrix.REQUIRED_METRICS:
            for token in ["NaN", "Infinity", "-Infinity", "1e309"]:
                with self.subTest(key=key, token=token):
                    result = self.complete_result()
                    result["metrics"][key] = json.loads(token)
                    self.assertEqual(
                        scale_matrix.validate_result(result),
                        [f"metrics.{key} must be a finite number"],
                    )

    def test_resource_metrics_reject_negative_values(self):
        for key in scale_matrix.REQUIRED_METRICS:
            if key == "task_utility":
                continue
            with self.subTest(key=key):
                result = self.complete_result()
                result["metrics"][key] = -1
                self.assertEqual(
                    scale_matrix.validate_result(result),
                    [f"metrics.{key} must be nonnegative"],
                )

    def test_count_metrics_require_integers(self):
        for key in ["rss_bytes", "starvation_count"]:
            for value in [0.5, 1.0]:
                with self.subTest(key=key, value=value):
                    result = self.complete_result()
                    result["metrics"][key] = value
                    self.assertEqual(
                        scale_matrix.validate_result(result),
                        [f"metrics.{key} must be an integer"],
                    )

    def test_signed_utility_fractional_measurements_and_large_counts_are_valid(self):
        result = self.complete_result()
        result["metrics"].update(
            task_utility=-0.25,
            p99_ms=0.125,
            throughput_per_host=10.5,
            queue_age_ms=0.25,
            rss_bytes=2**64,
        )
        self.assertEqual(scale_matrix.validate_result(result), [])

    def test_integer_metrics_do_not_require_conversion_to_float(self):
        result = self.complete_result()
        result["metrics"] = {key: 10**1000 for key in scale_matrix.REQUIRED_METRICS}
        result["metrics"]["task_utility"] *= -1
        self.assertEqual(scale_matrix.validate_result(result), [])

    def test_missing_metric_does_not_become_zero(self):
        result = self.complete_result()
        del result["metrics"]["rss_bytes"]
        self.assertEqual(
            scale_matrix.validate_result(result), ["metrics.rss_bytes is required"]
        )

    def test_cli_rejects_malformed_json_without_traceback(self):
        for value in ["", "{", '{"size": }']:
            with self.subTest(value=value):
                process = subprocess.run(
                    [sys.executable, str(MODULE_PATH), "validate", "-"],
                    input=value,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(process.returncode, 1)
                self.assertEqual(process.stdout, "")
                self.assertIn("invalid JSON:", process.stderr)
                self.assertNotIn("Traceback", process.stderr)

    def test_cli_rejects_nonfinite_metric(self):
        result = self.complete_result()
        result["metrics"]["task_utility"] = float("nan")
        process = subprocess.run(
            [sys.executable, str(MODULE_PATH), "validate", "-"],
            input=json.dumps(result),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stdout, "")
        self.assertEqual(process.stderr, "metrics.task_utility must be a finite number\n")

    def test_cli_accepts_integer_metrics_beyond_float_range(self):
        result = self.complete_result()
        result["metrics"]["rss_bytes"] = 10**1000
        process = subprocess.run(
            [sys.executable, str(MODULE_PATH), "validate", "-"],
            input=json.dumps(result),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0)
        self.assertEqual(process.stdout, "valid qualification result shape\n")
        self.assertEqual(process.stderr, "")


if __name__ == "__main__":
    unittest.main()
