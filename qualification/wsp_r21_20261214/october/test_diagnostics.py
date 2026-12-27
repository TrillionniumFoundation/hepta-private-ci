"""Independent finite extrema and collection-failure checks; no market downloads."""

import itertools
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import numpy as np
import collect
import missing_targets
import stage_gate


class MissingTargetChecks(unittest.TestCase):
    def test_bounds_equal_every_vertex_of_completion_box(self):
        x = np.array([[1., 0.], [1., 1.], [-1., 1.], [1., -1.], [0., 1.]])
        y = np.array([.7, 0., -.2, 0., 0.])
        missing = np.array([False, True, False, True, True])
        q = np.array([[1., 0.], [1., 1.], [-1., 1.], [0., 1.], [0., 0.]])
        result = missing_targets.bounds(x, y, missing, q)
        values = []
        for signs in itertools.product((-4., 4.), repeat=3):
            complete = y.copy()
            complete[missing] = signs
            # Independent augmented least squares, not the normal-equation solver.
            solution = np.linalg.lstsq(np.vstack([x, 4. * np.eye(2)]),
                                      np.r_[complete, np.zeros(2)], rcond=None)[0]
            values.append(q @ solution)
        np.testing.assert_allclose(result["lower"], np.min(values, axis=0), atol=1e-13)
        np.testing.assert_allclose(result["upper"], np.max(values, axis=0), atol=1e-13)
        self.assertLess(result["normal_residual"], 1e-12)

    def test_complete_labels_collapse_to_single_prediction(self):
        x = np.array([[1., 0.], [0., 1.]])
        result = missing_targets.bounds(x, np.array([1., -1.]), np.zeros(2, bool), x)
        np.testing.assert_array_equal(result["lower"], result["upper"])
        with self.assertRaises(ValueError):
            missing_targets.bounds(x, np.array([1., 0.]), np.array([True, False]), x)


class CollectionChecks(unittest.TestCase):
    def test_rate_limit_does_not_fall_back_to_another_origin(self):
        with tempfile.TemporaryDirectory() as folder:
            error = urllib.error.HTTPError("https://www.dukascopy.com/", 429,
                                           "rate limited", {"Retry-After": "60"}, None)
            with patch("collect.urllib.request.urlopen", side_effect=error) as call:
                result = collect.fetch_one(Path(folder), 5, 5, None)
            self.assertEqual(call.call_count, 1)
            self.assertFalse(result["complete"])
            self.assertEqual(result["errors"][0]["retry_after"], "60")
            self.assertFalse(list(Path(folder).rglob("*.bi5")))

    def test_changed_cached_source_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            p = root / "2026/09/05/05h_ticks.bi5"
            p.parent.mkdir(parents=True)
            p.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "published stage0 bytes changed"):
                collect.fetch_one(root, 5, 5, {"sha256": "0" * 64, "bytes": 7})

    def test_changed_frozen_artifact_refuses_next_stage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "runtime-fit.json"
            source.write_bytes(b"{}")
            (root / "stage0.json").write_bytes(b"{}")
            paths = {"runtime_fit": source, "stage0_receipt": root / "stage0.json",
                     "ci_fit": stage_gate.input_guard.PRIOR / "october/fit.json"}
            document = {"schema": stage_gate.SCHEMA, "next_stage": 1,
                        "artifacts": {role: {"path": str(path), "sha256": collect.sha(path.read_bytes())}
                                      for role, path in paths.items()}}
            self.assertEqual(set(stage_gate.frozen_artifacts(document, 1, root)), set(paths))
            source.write_bytes(b'{"changed":true}')
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                stage_gate.frozen_artifacts(document, 1, root)


if __name__ == "__main__":
    unittest.main()
