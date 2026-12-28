"""Independent scalar and retained-array checks; no new model inference."""
import hashlib
import json
from pathlib import Path
import unittest
import numpy as np
from probability_dual_risk import zero_risk_probability_candidate

ROOT = Path(__file__).resolve().parent


class ProbabilityConstructionTests(unittest.TestCase):
    def test_exact_one_token_zero_risk_solution(self):
        u, report = zero_risk_probability_candidate([[1., 1.]], [[0.]], np.array([0.]),
            np.array([0]), np.empty((0, 2)), [[1., 0.]])
        self.assertTrue(report["accepted"])
        np.testing.assert_allclose(u[:, 0], [0., np.log(.951/.049)], atol=1e-12, rtol=0)
        self.assertEqual(report["risk"], 0.)

    def test_retained_probabilities_and_risk_in_original_coordinates(self):
        folder = ROOT / "zero_risk_local_v1"
        result = json.loads((folder / "RESULTS.json").read_text())
        source = ROOT / "inputs" / "INPUTS.npz"
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), result["protocol"]["input_sha256"])
        with np.load(source, allow_pickle=False) as archive:
            data = {name: archive[name] for name in archive.files}
        with np.load(folder / "CANDIDATE.npz", allow_pickle=False) as archive:
            candidates = {name: archive[name] for name in archive.files}
        mapping = {int(t): j for j, t in enumerate(data["writable"])}
        targets = [mapping[int(t)] for t in data["targets"]]
        for name, stored_name in [("ideal_update", "ideal_candidate"), ("fp32_cache_update", "fp32_cache_candidate")]:
            u, expected = candidates[name], result[stored_name]
            probabilities = []
            for i, feature in enumerate(data["teacher_hidden"].astype(float)):
                logits = data["teacher_writable_logits"][i].astype(float) + feature @ u
                augmented = np.append(logits, data["teacher_frozen_logsumexp"][i])
                weights = np.exp(augmented - np.max(augmented))
                probabilities.append(weights[targets[i]] / np.sum(weights))
            probability = float(np.prod(probabilities))
            self.assertGreaterEqual(probability, .95)
            self.assertAlmostEqual(probability, expected["path_probability"], places=12)
            r = np.vstack((data["calibration_hidden"], data["transfer_hidden"])).astype(float)
            risk = sum(float(np.dot(feature @ u, feature @ u)) for feature in r) / (2 * len(r))
            self.assertLessEqual(risk, .000025)
            self.assertAlmostEqual(risk, expected["risk96"], delta=1e-20)
            protection = np.max(np.abs(data["protection_hidden"].astype(float) @ u))
            self.assertLessEqual(protection, 1e-5)
        parent = data["parent_rows"].astype(float)
        exact_installed_difference = (parent+candidates["ideal_update"].T).astype(np.float32).astype(float).T-parent.T
        np.testing.assert_array_equal(exact_installed_difference, candidates["fp32_cache_update"])


if __name__ == "__main__":
    unittest.main()
