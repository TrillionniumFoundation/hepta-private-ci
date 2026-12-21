"""Endpoint accounting checks independent of expensive trajectory fitting."""

import json
from pathlib import Path
import tempfile
import unittest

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
        self.assertIsNone(rows[2]["matched_quality_time_ratio"])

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


if __name__ == "__main__":
    unittest.main()
