"""Independent raw-result arithmetic and archive reproducibility checks."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np

import collect_noise_evidence as evidence


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.run = self.root / "synthetic_development"
        self.run.mkdir()
        parameters = [.4, .5, .6, .7, .8]
        self.protocol = {"schema": "test", "development_seeds": [11], "noise_standard_deviations": [0., 1e-7],
            "train_trajectories": 1, "train_steps": 2, "heldout_trajectories": 1, "heldout_steps": 2,
            "methods": ["prefix", "bp"], "bounds": [[0., 1.]] * 5, "teacher_parameters": parameters,
            "holdout_rmse_floor": 1e-8, "holdout_rmse_noise_multiplier": 2., "mass_tolerance": 3e-13}
        self.write(self.run / "receipt.json", {"mode": "development", "source_commit": "a" * 40,
                                               "protocol": self.protocol})
        rows = []
        for level, noise_std in enumerate(self.protocol["noise_standard_deviations"]):
            directory = self.run / f"seed11_level{level}"
            directory.mkdir()
            arrays = {}
            for split in ("clean_train", "heldout"):
                arrays.update({split + "_u": np.zeros((1, 2, 3)), split + "_b0": np.ones((1, 3)),
                               split + "_x0": np.ones((1, 4)), split + "_target": np.full((1, 2, 2), .2)})
            arrays["normalized_noise"] = np.ones((1, 2, 2))
            arrays["noisy_train_target"] = arrays["clean_train_target"] + noise_std
            np.savez_compressed(directory / "observations.npz", **arrays)
            methods = {}
            for method, seconds in (("prefix", 2.), ("bp", 10.)):
                predictions = arrays["heldout_target"].copy()
                if method == "prefix" and noise_std > 0:
                    predictions += 3 * noise_std
                rmse = float(np.sqrt(np.mean((predictions - arrays["heldout_target"]) ** 2)))
                passed = rmse <= max(1e-8, 2 * noise_std)
                methods[method] = {"status": "candidate", "parameters": parameters, "endpoint_pass": passed,
                    "rmse": rmse, "parameter_max_error": 0., "mass_error": 0.,
                    "inclusive_seconds": seconds, "exclusive_seconds": seconds - 1.}
                self.write(directory / (method + "_before_heldout.json"), {"parameters": parameters})
                np.savez_compressed(directory / (method + "_predictions.npz"), predictions=predictions)
                rows.append({"noise_std": noise_std, "method": method, "cases": 1, "endpoint_passes": int(passed),
                    "inclusive_seconds": seconds, "rmse": [rmse], "parameter_max_error": [0.],
                    "matched_quality_time_ratio": 5. if method == "prefix" and passed else None})
            self.write(directory / "result.json", {"seed": 11, "noise_std": noise_std, "methods": methods,
                "learner_keys": ["u", "x0", "b0", "target"], "common_seconds_per_arm": 1.})
        self.write(self.run / "summary.json", {"rows": rows, "wall_seconds": 22.})

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value))

    def test_recomputes_all_gates_and_reproducibly_archives_every_byte(self):
        first = evidence.collect([self.run], self.root / "first")
        second = evidence.collect([self.run], self.root / "second")
        self.assertEqual(first["archive"]["sha256"], second["archive"]["sha256"])
        self.assertTrue(first["archive"]["includes_failed_development"])
        rows = first["runs"][0]["rows"]
        self.assertEqual(rows[0]["matched_quality_time_ratio"], 5.)
        self.assertIsNone(rows[2]["matched_quality_time_ratio"])
        manifest = evidence.load_json(self.root / "first" / "RAW_MANIFEST.json")
        with zipfile.ZipFile(self.root / "first" / first["archive"]["file"]) as packed:
            self.assertEqual(set(packed.namelist()), {item["path"] for item in manifest["files"]})
            for item in manifest["files"]:
                self.assertEqual(hashlib.sha256(packed.read(item["path"])).hexdigest(), item["sha256"])
        with self.assertRaises(FileExistsError):
            evidence.collect([self.run], self.root / "first")

    def test_rejects_changed_normalized_noise_and_unpaired_observations(self):
        path = self.run / "seed11_level1" / "observations.npz"
        with np.load(path, allow_pickle=False) as packed:
            arrays = {name: packed[name] for name in packed.files}
        arrays["normalized_noise"] *= 2
        arrays["noisy_train_target"] = arrays["clean_train_target"] + 1e-7 * arrays["normalized_noise"]
        np.savez_compressed(path, **arrays)
        with self.assertRaisesRegex(ValueError, "unpaired"):
            evidence.inspect_run(self.run)

    def test_rejects_candidate_change_after_selection(self):
        path = self.run / "seed11_level0" / "prefix_before_heldout.json"
        candidate = evidence.load_json(path)
        candidate["parameters"][0] += .01
        self.write(path, candidate)
        with self.assertRaisesRegex(ValueError, "candidate changed"):
            evidence.inspect_run(self.run)

    def test_rejects_stale_rmse_and_unfunded_inclusive_time(self):
        path = self.run / "seed11_level0" / "result.json"
        original = evidence.load_json(path)
        for field, value, message in (("rmse", 1., "RMSE"), ("inclusive_seconds", 2.5, "clock")):
            modified = copy.deepcopy(original)
            modified["methods"]["prefix"][field] = value
            self.write(path, modified)
            with self.assertRaisesRegex(ValueError, message):
                evidence.inspect_run(self.run)

    def test_rejects_speed_ratio_when_quality_failed(self):
        path = self.run / "summary.json"
        summary = evidence.load_json(path)
        summary["rows"][2]["matched_quality_time_ratio"] = 5.
        self.write(path, summary)
        with self.assertRaisesRegex(ValueError, "inadmissible speed"):
            evidence.inspect_run(self.run)

    def test_rejects_missing_case_and_duplicate_run_names(self):
        with self.assertRaisesRegex(ValueError, "basenames"):
            evidence.collect([self.run, self.run], self.root / "duplicate")
        (self.run / "seed11_level1" / "result.json").unlink()
        with self.assertRaises(FileNotFoundError):
            evidence.inspect_run(self.run)


if __name__ == "__main__":
    unittest.main()
