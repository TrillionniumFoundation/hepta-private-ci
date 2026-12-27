import importlib.util
import json
import pathlib
import unittest

MODULE_PATH = pathlib.Path(__file__).with_name("scale_matrix.py")
spec = importlib.util.spec_from_file_location("scale_matrix", MODULE_PATH)
assert spec and spec.loader
scale_matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scale_matrix)


class ScaleMatrixTests(unittest.TestCase):
    def valid_result(self):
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

    def test_non_object_result_is_rejected_without_raising(self):
        for value in (None, [], "result", 1, True):
            with self.subTest(value=value):
                self.assertEqual(
                    scale_matrix.validate_result(value), ["result must be an object"]
                )

    def test_size_requires_an_exact_registered_integer(self):
        for value in (True, False, 1.0, 8.0, "8", None):
            with self.subTest(value=value):
                result = self.valid_result()
                result["size"] = value
                self.assertTrue(scale_matrix.validate_result(result))

    def test_required_metrics_reject_non_numeric_values(self):
        for key in scale_matrix.REQUIRED_METRICS:
            for value in (None, "0", True, False, [], {}):
                with self.subTest(key=key, value=value):
                    result = self.valid_result()
                    result["metrics"][key] = value
                    self.assertTrue(scale_matrix.validate_result(result))

    def test_required_metrics_reject_non_finite_values(self):
        for key in scale_matrix.REQUIRED_METRICS:
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(key=key, value=value):
                    result = self.valid_result()
                    result["metrics"][key] = value
                    self.assertTrue(scale_matrix.validate_result(result))

    def test_resource_metrics_reject_negative_values(self):
        for key in scale_matrix.REQUIRED_METRICS:
            if key == "task_utility":
                continue
            with self.subTest(key=key):
                result = self.valid_result()
                result["metrics"][key] = -1
                self.assertTrue(scale_matrix.validate_result(result))

    def test_byte_and_event_counts_require_exact_integers(self):
        for key in ("rss_bytes", "starvation_count"):
            for value in (0.0, 1.0, 0.5):
                with self.subTest(key=key, value=value):
                    result = self.valid_result()
                    result["metrics"][key] = value
                    self.assertTrue(scale_matrix.validate_result(result))

    def test_signed_utility_large_integers_and_extra_keys_remain_valid(self):
        result = self.valid_result()
        result["metrics"]["task_utility"] = -0.25
        result["metrics"]["rss_bytes"] = 10**400
        result["metrics"]["queue_age_ms"] = 10**400
        result["metrics"]["throughput_per_host"] = 0.5
        result["metrics"]["custom_metric"] = "not a required metric"
        result["metadata"] = {"custom": True}
        self.assertEqual(scale_matrix.validate_result(result), [])


if __name__ == "__main__":
    unittest.main()
