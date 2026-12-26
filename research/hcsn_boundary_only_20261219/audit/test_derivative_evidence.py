"""Synthetic saved-record fixtures, not scientific development/qualification runs."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np

import collect_derivative_pair as evidence


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def counts(mode, gradients, losses, optimizers):
    return {"gradient_evaluations": gradients, "loss_evaluations": losses,
            "forward_trajectories": gradients + losses, "optimizer_calls": optimizers,
            "tangent_trajectories": 5 * gradients if mode == "forward" else 0,
            "reverse_trajectories": gradients if mode == "reverse" else 0,
            "scalar_qvi_solves": 6 * (gradients + losses), "scalar_root_iterations": 0,
            "finite_cell_steps": 6 * (gradients + losses),
            "local_adjoint_steps": 6 * gradients if mode == "reverse" else 0,
            "local_tangent_steps": 30 * gradients if mode == "forward" else 0}


def fixture(directory):
    protocol = {"schema": "hcsn.derivative-pair.optimizer-attribution.v1", "arms": list(evidence.MODES),
                "qualification_seeds": [45125], "noise_standard_deviations": [0.],
                "train_trajectories": 1, "train_steps": 2, "heldout_trajectories": 1, "heldout_steps": 2,
                "initial_parameters": [[.2] * 5, [.3] * 5], "bounds": [[0., 2.]] * 5,
                "teacher_parameters": [.5] * 5, "gradient_absolute_tolerance": 2e-8,
                "loss_scale": .02, "holdout_rmse_floor": .02, "holdout_rmse_noise_multiplier": 2., "mass_tolerance": 3e-13}
    case_directory = directory / "seed45125_level0"
    case_directory.mkdir(parents=True)
    arrays = {}
    for split in ("clean_train", "clean_heldout", "noisy_train"):
        arrays.update({split + "_u": np.zeros((1, 2, 3)), split + "_target": np.zeros((1, 2, 2)),
                       split + "_b0": np.ones((1, 3)), split + "_x0": np.ones((1, 6)) / 2})
    arrays["normalized_noise"] = np.ones((1, 2, 2))
    np.savez_compressed(case_directory / "observations.npz", **arrays)
    case = {"seed": 45125, "noise_std": 0., "common_seconds_per_arm": 2., "arm_order": ["reverse", "forward"], "methods": {}}
    for mode in evidence.MODES:
        qa = {"status": "passed", "analytic": [0.] * 5, "finite_difference": [0.] * 5,
              "maximum_error": 0., "counts": counts(mode, 1, 10, 0), "wall_seconds": .2}
        attempts = [{"status": "candidate", "start_index": index, "initial_parameters": start, "parameters": start,
                     "counts": counts(mode, 2, 1, 1),
                     "history": [{"parameters": start, "loss": .5, "gradient": [0.] * 5}] * 2, "wall_seconds": .5,
                     "train_loss": .25 if index == 0 else .125, "nfev": 2}
                    for index, start in enumerate(protocol["initial_parameters"])]
        totals = {name: qa["counts"][name] + sum(attempt["counts"][name] for attempt in attempts) for name in qa["counts"]}
        fit = {"mode": mode, "gradient_free": False, "gpt_wsp": False, "status": "candidate", "selected_attempt": 1,
               "parameters": [.3] * 5, "train_loss": .125, "counts": totals, "gradient_qa": qa,
               "attempts": attempts, "wall_seconds": 2.}
        write_json(case_directory / (mode + "_before_heldout.json"), fit)
        result = {"status": "candidate", "endpoint_pass": True, "parameters": [.3] * 5, "fit_counts": totals,
                  "exclusive_seconds": 3., "inclusive_seconds": 5., "rmse_ceiling": .02}
        for split in ("train", "heldout"):
            result[split] = {"rmse": .01, "mass_error": 0.}
            np.savez_compressed(case_directory / f"{mode}_{split}_predictions.npz",
                                predictions=np.full((1, 2, 2), .01), mass=np.ones((1, 3, 3)))
        case["methods"][mode] = result
    write_json(case_directory / "result.json", case)
    source_path = "research/hcsn_boundary_only_20261219/qvi_dynamic_derivative_pair_v1/PROTOCOL.json"
    snapshot = directory / "source_snapshot" / source_path
    write_json(snapshot, protocol)
    payload = snapshot.read_bytes()
    write_json(directory / "receipt.json", {"mode": "qualification", "source_commit": "a" * 40,
               "protocol": protocol, "source_manifest": [{"path": source_path, "bytes": len(payload),
               "sha256": hashlib.sha256(payload).hexdigest()}]})
    write_json(directory / "summary.json", {"process_wall_seconds": 8., "rows": [{"noise_std": 0., "complete": True,
               "cases": 1, "endpoint_passes": {"forward": 1, "reverse": 1},
               "inclusive_seconds": {"forward": 5., "reverse": 5.}, "matched_quality_reverse_over_forward": 1.}]})
    return protocol, arrays, case_directory


class DerivativeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.run = self.root / "synthetic_records"
        self.protocol, self.arrays, self.case = fixture(self.run)

    def test_full_verification_archive_readback_and_create_only(self):
        analysis = evidence.inspect_run(self.run)
        self.assertEqual(analysis["rows"][0]["matched_quality_reverse_over_forward"], 1.)
        output = self.root / "result"
        receipt = evidence.collect([self.run], output)
        manifest = evidence.load_json(output / "RAW_MANIFEST.json")
        with zipfile.ZipFile(output / receipt["archive"]) as archive:
            self.assertEqual(set(archive.namelist()), {item["path"] for item in manifest})
            self.assertEqual(receipt["members"], len(manifest))
        with self.assertRaises(FileExistsError):
            evidence.collect([self.run], output)

    def test_modified_noise_pairing_and_inputs_are_rejected(self):
        for name in ("noisy_train_target", "noisy_train_u", "normalized_noise"):
            changed = copy.deepcopy(self.arrays)
            changed[name].flat[0] += .1
            np.savez_compressed(self.case / "observations.npz", **changed)
            with self.subTest(name=name), self.assertRaises(ValueError):
                evidence.check_observations(self.case, self.protocol, 0., self.arrays)

    def test_missing_starts_wrong_selection_and_counts_are_rejected(self):
        original = evidence.load_json(self.case / "forward_before_heldout.json")
        variants = []
        missing = copy.deepcopy(original)
        missing["attempts"].pop()
        variants.append(missing)
        selected = copy.deepcopy(original)
        selected["selected_attempt"] = 0
        variants.append(selected)
        uncharged = copy.deepcopy(original)
        uncharged["counts"]["gradient_evaluations"] -= 1
        variants.append(uncharged)
        qa = copy.deepcopy(original)
        qa["gradient_qa"]["maximum_error"] = 1.
        variants.append(qa)
        history = copy.deepcopy(original)
        history["attempts"][0]["history"][0]["gradient"][0] = float("nan")
        variants.append(history)
        for index, changed in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                evidence.check_fit(changed, "forward", self.protocol)

    def test_mass_predictions_and_post_selection_edits_are_rejected(self):
        np.savez_compressed(self.case / "forward_heldout_predictions.npz",
                            predictions=np.full((1, 2, 2), .01), mass=np.full((1, 3, 3), 1.1))
        with self.assertRaises(ValueError):
            evidence.inspect_run(self.run)
        np.savez_compressed(self.case / "forward_heldout_predictions.npz",
                            predictions=np.full((1, 2, 2), .02), mass=np.ones((1, 3, 3)))
        with self.assertRaises(ValueError):
            evidence.inspect_run(self.run)
        np.savez_compressed(self.case / "forward_heldout_predictions.npz",
                            predictions=np.full((1, 2, 2), .01), mass=np.ones((1, 3, 3)))
        changed = evidence.load_json(self.case / "result.json")
        changed["methods"]["forward"]["parameters"][0] += .1
        write_json(self.case / "result.json", changed)
        with self.assertRaisesRegex(ValueError, "parameters changed after heldout"):
            evidence.inspect_run(self.run)

    def test_nonfinite_time_missing_counter_and_overlapping_archive_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "output inside raw run"):
            evidence.collect([self.run], self.run / "bad_output")
        candidate = evidence.load_json(self.case / "forward_before_heldout.json")
        del candidate["counts"]["optimizer_calls"]
        with self.assertRaisesRegex(ValueError, "operation count schema"):
            evidence.check_fit(candidate, "forward", self.protocol)
        summary = evidence.load_json(self.run / "summary.json")
        summary["process_wall_seconds"] = float("nan")
        write_json(self.run / "summary.json", summary)
        with self.assertRaisesRegex(ValueError, "process wall time"):
            evidence.inspect_run(self.run)

    def test_summary_ratio_and_source_snapshot_changes_are_rejected(self):
        summary = evidence.load_json(self.run / "summary.json")
        summary["rows"][0]["matched_quality_reverse_over_forward"] = 2.
        write_json(self.run / "summary.json", summary)
        with self.assertRaises(ValueError):
            evidence.inspect_run(self.run)
        receipt = evidence.load_json(self.run / "receipt.json")
        source = self.run / "source_snapshot" / receipt["source_manifest"][0]["path"]
        source.write_text(source.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "source snapshot identity"):
            evidence.inspect_run(self.run)


if __name__ == "__main__":
    unittest.main()
