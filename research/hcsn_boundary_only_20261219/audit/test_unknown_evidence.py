"""Tiny synthetic records, with no model execution or experimental RNG."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import collect_unknown_state as evidence


def write_json(path, value):
    path.write_text(json.dumps(value))


def counters(number, steps, gradients=0, losses=0, optimizers=0, forward=None, generation=False):
    forward = number * (gradients + losses) if forward is None else forward
    reverse = number * gradients
    result = {"forward_trajectories": forward, "reverse_trajectories": reverse, "scalar_qvi_solves": 3 * steps * forward,
              "scalar_root_iterations": 0, "finite_cell_steps": 3 * steps * forward, "local_adjoint_steps": 3 * steps * reverse}
    if not generation:
        result.update(gradient_evaluations=gradients, loss_evaluations=losses, optimizer_calls=optimizers)
    return result


def combine_counts(records):
    names = set().union(*(record.keys() for record in records))
    return {name: sum(record.get(name, 0) for record in records) for name in names}


def initial_state(logit, boundary):
    blocks = []
    for size in (6, 7, 8):
        values = np.r_[np.full(size - 1, np.exp(logit)), 1.]
        blocks.append(values / values.sum())
    return np.concatenate(blocks), np.array([boundary, boundary, .6])


def fit_record(protocol, mode, number, steps, loss, selected=1, frozen=None):
    attempts = []
    for index, initialization in enumerate(protocol["state_initializations"]):
        local = [initialization["logit"]] * 18 + [initialization["boundary"]] * 2
        vector = (protocol["initial_parameters"][index] if frozen is None else []) + (local * number if mode == "latent" else [])
        value = float(loss + (.03 if index != selected else 0.))
        attempts.append({"status": "candidate", "initial_vector": vector, "vector": vector, "train_loss": value,
                         "counts": counters(number, steps, 1, 1, 1), "history": [{"vector": vector, "loss": value, "gradient": [.01] * len(vector)}],
                         "optimizer_success": False, "message": "synthetic bounded stop", "iterations": 1, "nfev": 1, "njev": 1, "wall_seconds": .03})
    probes = [{"analytic": .2 * (index + 1), "central_difference": .2 * (index + 1) + 1e-12}
              for index in range(protocol["gradient_qa_directions"])]
    quality = {"status": "passed", "loss": attempts[0]["train_loss"], "probes": probes,
               "maximum_error": max(abs(item["analytic"] - item["central_difference"]) for item in probes),
               "counts": counters(number, steps, 1, 2 * len(probes)), "wall_seconds": .02}
    return {"status": "candidate", "mode": mode, "fixed_parameters": frozen, "vector": attempts[selected]["vector"],
            "selected_attempt": selected, "train_loss": float(loss), "attempts": attempts, "gradient_qa": quality,
            "counts": combine_counts([quality["counts"], *[entry["counts"] for entry in attempts]]),
            "gradient_free": False, "teacher_initial_state_access": mode == "oracle", "wall_seconds": .1}


def reject_quality(record):
    record["gradient_qa"]["probes"][0]["central_difference"] += .1
    record["gradient_qa"]["maximum_error"] = max(abs(item["analytic"] - item["central_difference"])
                                                for item in record["gradient_qa"]["probes"])
    record["gradient_qa"]["status"] = "rejected"
    record.update(status="rejected", vector=None, counts=record["gradient_qa"]["counts"].copy())
    for name in ("selected_attempt", "train_loss"):
        del record[name]
    record["attempts"] = [{"status": "not_run", "initial_vector": attempt["initial_vector"], "history": [],
                           "counts": {name: 0 for name in record["counts"]}, "wall_seconds": .001}
                          for attempt in record["attempts"]]
    return record


class UnknownEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.protocol = json.loads((Path(__file__).resolve().parents[1] / "qvi_unknown_state_v1/PROTOCOL.json").read_text())
        self.protocol.update(development_seeds=[45125], qualification_seeds=[], train_prefix_steps=3,
                             train_forecast_steps=2, calibration_steps=2, new_forecast_steps=3)
        self.directories = []
        for level, noise in enumerate(self.protocol["noise_standard_deviations"]):
            directory = self.root / f"synthetic_case_{level}"
            directory.mkdir()
            self.directories.append(directory)
            self.make_case(directory, level, noise)

    def make_case(self, directory, level, noise):
        arrays = {}
        for split, number, prefix in (("train", 3, 3), ("new", 2, 2)):
            initial = np.concatenate([np.arange(1, size + 1) / np.arange(1, size + 1).sum() for size in (6, 7, 8)])
            arrays[split + "_x0"] = np.stack([initial] * number)
            arrays[split + "_b0"] = np.tile([.4, .5, .7], (number, 1))
            arrays[split + "_u"] = np.zeros((number, 5, 3))
            arrays[split + "_teacher_x"] = np.repeat(arrays[split + "_x0"][:, None, :], 6, axis=1)
            arrays[split + "_teacher_b"] = np.repeat(arrays[split + "_b0"][:, None, :], 6, axis=1)
            arrays[split + "_teacher_e"] = np.full((number, 5, 3), .02)
            arrays[split + "_target"] = arrays[split + "_teacher_e"][:, :, 1:].copy()
            arrays[split + "_normalized_noise"] = np.cos(np.arange(number * prefix * 2)).reshape(number, prefix, 2)
        np.savez_compressed(directory / "observations.npz", **arrays)
        offset = (45125 + level) % 3
        case = {"seed": 45125, "noise_std": noise, "common_seconds_per_arm": .25,
                "arm_order": self.protocol["arms"][offset:] + self.protocol["arms"][:offset],
                "generation_counts": {split: counters(number, 5, forward=number, generation=True) for split, number in (("train", 3), ("new", 2))},
                "methods": {}}
        for mode in self.protocol["arms"]:
            report, losses = {}, {}
            for split, number, prefix in (("train", 3, 3), ("new", 2, 2)):
                if mode == "oracle":
                    states, boundaries = arrays[split + "_x0"].copy(), arrays[split + "_b0"].copy()
                else:
                    selections = ([1] * number if split == "train" else [1, 0]) if mode == "latent" else [0] * number
                    decoded = [initial_state(.1 if selected else 0., .5 if selected else .6) for selected in selections]
                    states, boundaries = np.stack([entry[0] for entry in decoded]), np.stack([entry[1] for entry in decoded])
                prediction = arrays[split + "_target"].copy()
                prediction[:, :prefix] += 2e-5 if mode == "nominal" else 1e-5
                prediction[:, prefix:] += .002 if mode == "nominal" else 0.
                masses = np.ones((number, 6, 3))
                np.savez_compressed(directory / f"{mode}_{split}_forecast.npz", prediction=prediction, mass=masses, x0=states, b0=boundaries)
                observed = arrays[split + "_target"][:, :prefix] + noise * arrays[split + "_normalized_noise"]
                losses[split] = .5 * np.mean((prediction[:, :prefix] - observed) ** 2, axis=(1, 2)) / .02 ** 2
                report[split + "_future"] = {
                    "forecast_rmse": float(np.sqrt(np.mean((prediction[:, prefix:] - arrays[split + "_target"][:, prefix:]) ** 2))),
                    "clean_prefix_rmse": float(np.sqrt(np.mean((prediction[:, :prefix] - arrays[split + "_target"][:, :prefix]) ** 2))),
                    "mass_error": 0., "initial_state_mean_l1_error": float(np.mean(np.sum(abs(states - arrays[split + "_x0"]), axis=1))),
                    "counts": counters(number, 5, forward=number)}
            fitted = fit_record(self.protocol, mode, 3, 3, losses["train"].mean())
            write_json(directory / f"{mode}_before_forecast.json", fitted)
            parameters = fitted["vector"][:5]
            report.update(status="candidate", fit_counts=fitted["counts"], fit_seconds=.1, parameters=parameters,
                          parameter_max_error=float(np.max(np.abs(np.array(parameters) - self.protocol["teacher_parameters"]))),
                          exclusive_seconds=1., inclusive_seconds=1.25)
            if mode == "latent":
                calibrated = [fit_record(self.protocol, mode, 1, 2, loss, selected=1 - index, frozen=parameters)
                              for index, loss in enumerate(losses["new"])]
                for index, item in enumerate(calibrated):
                    write_json(directory / f"latent_calibration{index}_before_forecast.json", item)
                report["calibrations"] = [{"trajectory": index, "status": "candidate", "counts": item["counts"], "wall_seconds": .1}
                                          for index, item in enumerate(calibrated)]
                report.update(calibration_counts=combine_counts([entry["counts"] for entry in calibrated]), calibration_seconds=.2)
            report["rmse_ceiling"] = max(self.protocol["forecast_rmse_floor"], self.protocol["forecast_rmse_noise_multiplier"] * noise)
            report["endpoint_pass"] = all(report[split + "_future"]["forecast_rmse"] <= report["rmse_ceiling"] for split in ("train", "new"))
            case["methods"][mode] = report
        write_json(directory / "result.json", case)

    def rewrite_arrays(self, directory, filename, change):
        path = directory / filename
        with np.load(path, allow_pickle=False) as packed:
            arrays = {name: packed[name] for name in packed.files}
        change(arrays)
        np.savez_compressed(path, **arrays)

    def test_complete_records_admit_scientific_failures_and_charge_work_once(self):
        analysis = evidence.inspect_cases(self.directories, self.protocol)
        self.assertEqual(analysis["evidence_status"], "valid")
        self.assertEqual(analysis["supplied_levels"], {"45125": [0, 1, 2]})
        for result in analysis["cases"]:
            self.assertFalse(result["arms"]["nominal"]["scientific_gate_pass"])
            self.assertTrue(result["arms"]["latent"]["scientific_gate_pass"])
            self.assertEqual(result["counted_work"]["scalar_qvi_solves"], 1323)
            self.assertEqual(result["counted_work"]["local_adjoint_steps"], 279)
            self.assertEqual(result["stage_seconds_once"], 3.25)

    def test_corrupted_saved_initial_state_or_boundary_is_invalid(self):
        directory = self.directories[0]
        for field in ("x0", "b0"):
            with self.subTest(field=field):
                self.make_case(directory, 0, 0.)
                self.rewrite_arrays(directory, "latent_new_forecast.npz", lambda arrays: arrays[field].__setitem__((0, 0), arrays[field][0, 0] + .001))
                result = evidence.inspect_case(directory, self.protocol)
                self.assertEqual(result["evidence_status"], "invalid")
                self.assertIn("selected vector", result["issues"][0])

    def test_calibration_weights_must_match_exactly(self):
        path = self.directories[0] / "latent_calibration1_before_forecast.json"
        record = evidence.load_json(path)
        record["fixed_parameters"][0] += 1e-14
        write_json(path, record)
        result = evidence.inspect_case(path.parent, self.protocol)
        self.assertEqual(result["evidence_status"], "invalid")
        self.assertIn("frozen weights", result["issues"][0])

    def test_corrupted_prediction_is_not_excused_as_scientific_failure(self):
        directory = self.directories[0]
        self.rewrite_arrays(directory, "nominal_train_forecast.npz", lambda arrays: arrays["prediction"].__setitem__((0, 4, 1), .5))
        result = evidence.inspect_case(directory, self.protocol)
        self.assertEqual(result["evidence_status"], "invalid")
        self.assertIn("forecast metric", result["issues"][0])

    def test_selected_loss_is_recomputed_from_noisy_prefix(self):
        directory = self.directories[1]
        path = directory / "nominal_before_forecast.json"
        record = evidence.load_json(path)
        record["train_loss"] += .01
        record["attempts"][1]["train_loss"] += .01
        record["attempts"][1]["history"][0]["loss"] += .01
        write_json(path, record)
        result = evidence.inspect_case(directory, self.protocol)
        self.assertEqual(result["evidence_status"], "invalid")
        self.assertIn("raw prefix", result["issues"][0])

    def test_no_later_selection_or_nonminimum_candidate(self):
        directory = self.directories[0]
        for mutation in ("parameters", "selected_attempt"):
            with self.subTest(mutation=mutation):
                self.make_case(directory, 0, 0.)
                filename = "result.json" if mutation == "parameters" else "nominal_before_forecast.json"
                record = evidence.load_json(directory / filename)
                if mutation == "parameters":
                    record["methods"]["nominal"]["parameters"][0] += .001
                else:
                    record["selected_attempt"] = 0
                write_json(directory / filename, record)
                self.assertEqual(evidence.inspect_case(directory, self.protocol)["evidence_status"], "invalid")

    def test_invalid_counts_timing_and_qa_are_rejected(self):
        directory = self.directories[0]
        for mutation in ("counts", "clock", "qa", "nonfinite", "bounds"):
            with self.subTest(mutation=mutation):
                self.make_case(directory, 0, 0.)
                filename = "result.json" if mutation == "clock" else "nominal_before_forecast.json"
                record = evidence.load_json(directory / filename)
                if mutation == "clock":
                    record["methods"]["nominal"]["inclusive_seconds"] = 1.
                elif mutation == "counts":
                    record["attempts"][0]["counts"]["finite_cell_steps"] += 1
                elif mutation == "qa":
                    record["gradient_qa"]["maximum_error"] = .1
                elif mutation == "nonfinite":
                    record["gradient_qa"]["probes"][0]["analytic"] = float("nan")
                else:
                    record["attempts"][1]["vector"][0] = 99.
                write_json(directory / filename, record)
                self.assertEqual(evidence.inspect_case(directory, self.protocol)["evidence_status"], "invalid")

    def test_zero_level_noise_change_requires_cross_level_pairing(self):
        directory = self.directories[0]
        self.rewrite_arrays(directory, "observations.npz", lambda arrays: arrays["train_normalized_noise"].__setitem__((0, 0, 0), 99.))
        self.assertEqual(evidence.inspect_case(directory, self.protocol)["evidence_status"], "valid")
        self.assertEqual(evidence.inspect_cases(self.directories, self.protocol)["evidence_status"], "invalid")
        self.assertEqual(evidence.inspect_cases([self.directories[1]] * 2, self.protocol)["evidence_status"], "invalid")

    def test_missing_artifact_is_incomplete(self):
        directory = self.directories[0]
        (directory / "latent_calibration1_before_forecast.json").unlink()
        self.assertEqual(evidence.inspect_case(directory, self.protocol)["evidence_status"], "incomplete")

    def test_mass_gate_failure_remains_valid_evidence(self):
        directory = self.directories[0]
        self.rewrite_arrays(directory, "latent_train_forecast.npz", lambda arrays: arrays["mass"].__setitem__((0, -1, 0), 1.000001))
        record = evidence.load_json(directory / "result.json")
        record["methods"]["latent"]["train_future"]["mass_error"] = abs(1.000001 - 1.)
        record["methods"]["latent"]["endpoint_pass"] = False
        write_json(directory / "result.json", record)
        result = evidence.inspect_case(directory, self.protocol)
        self.assertEqual(result["evidence_status"], "valid")
        self.assertFalse(result["arms"]["latent"]["scientific_gate_pass"])

    def test_recorded_qa_rejection_is_valid_and_other_arms_are_checked(self):
        directory = self.directories[0]
        fitted = reject_quality(evidence.load_json(directory / "nominal_before_forecast.json"))
        write_json(directory / "nominal_before_forecast.json", fitted)
        case = evidence.load_json(directory / "result.json")
        case["methods"]["nominal"] = {"status": "rejected", "endpoint_pass": False, "fit_counts": fitted["counts"],
                                      "fit_seconds": fitted["wall_seconds"], "exclusive_seconds": .2, "inclusive_seconds": .45}
        write_json(directory / "result.json", case)
        for split in ("train", "new"):
            (directory / f"nominal_{split}_forecast.npz").unlink()
        result = evidence.inspect_case(directory, self.protocol)
        self.assertEqual(result["evidence_status"], "valid")
        self.assertEqual(set(result["arms"]), {"nominal", "latent", "oracle"})
        self.assertEqual(result["arms"]["nominal"]["failure_phase"], "fit")
        self.assertEqual(result["arms"]["nominal"]["counts"], fitted["counts"])
        self.assertEqual(result["arms"]["nominal"]["prediction_coverage"], "not_produced")
        self.assertEqual(result["arms"]["nominal"]["fit_seconds"], .1)
        self.assertEqual(result["arms"]["nominal"]["inclusive_seconds"], .45)
        case["methods"]["oracle"]["train_future"]["forecast_rmse"] += .1
        write_json(directory / "result.json", case)
        self.assertEqual(evidence.inspect_case(directory, self.protocol)["evidence_status"], "invalid")

    def test_recorded_independent_calibration_rejection_keeps_known_costs(self):
        directory = self.directories[0]
        calibrated = reject_quality(evidence.load_json(directory / "latent_calibration1_before_forecast.json"))
        write_json(directory / "latent_calibration1_before_forecast.json", calibrated)
        case = evidence.load_json(directory / "result.json")
        report = case["methods"]["latent"]
        report.update(status="rejected", endpoint_pass=False, error="Independent calibration rejected")
        report["calibrations"][1].update(status="rejected", counts=calibrated["counts"])
        for name in ("calibration_counts", "calibration_seconds", "train_future", "new_future", "rmse_ceiling", "parameter_max_error"):
            del report[name]
        write_json(directory / "result.json", case)
        for split in ("train", "new"):
            (directory / f"latent_{split}_forecast.npz").unlink()
        result = evidence.inspect_case(directory, self.protocol)
        self.assertEqual(result["evidence_status"], "valid")
        self.assertEqual(result["arms"]["latent"]["failure_phase"], "calibration[1]")
        retained = [evidence.load_json(directory / name)["counts"] for name in
                    ("latent_before_forecast.json", "latent_calibration0_before_forecast.json", "latent_calibration1_before_forecast.json")]
        self.assertEqual(result["arms"]["latent"]["counts"], combine_counts(retained))
        self.assertFalse(result["arms"]["latent"]["raw_prefix_loss_checked"])
        self.assertEqual(result["arms"]["latent"]["known_calibration_seconds"], .2)

    def test_truncated_npz_and_boolean_summary_counter_are_invalid(self):
        directory = self.directories[0]
        (directory / "observations.npz").write_bytes(b"PK\x03\x04truncated")
        self.assertEqual(evidence.inspect_case(directory, self.protocol)["evidence_status"], "invalid")
        self.make_case(directory, 0, 0.)
        record = evidence.load_json(directory / "result.json")
        record["methods"]["nominal"]["fit_counts"]["scalar_root_iterations"] = False
        write_json(directory / "result.json", record)
        result = evidence.inspect_case(directory, self.protocol)
        self.assertEqual(result["evidence_status"], "invalid")
        self.assertIn("counters", result["issues"][0])

    def test_source_snapshot_identity_is_checked_without_imports(self):
        training = "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/run_training.py"
        payloads = {training: ("SOURCE_PATHS = " + repr([training]) + "\n").encode()}
        for name in ("run_forecast.py", "latent_fit.py", "test_latent_fit.py", "PROTOCOL.json"):
            payloads[evidence.SOURCE_DIRECTORY + "/" + name] = json.dumps(self.protocol).encode() if name.endswith(".json") else b"VALUE = 1\n"
        root, manifest = self.root / "source_snapshot", []
        for relative, payload in payloads.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
            manifest.append({"path": relative, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()})
        def git_source(arguments, **keywords):
            return payloads[arguments[2].split(":", 1)[1]]
        with patch.object(evidence.subprocess, "check_output", side_effect=git_source):
            self.assertEqual(evidence.verify_source(evidence.SOURCE_COMMIT, root, manifest, self.root), self.protocol)
            with self.assertRaisesRegex(ValueError, "coverage"):
                evidence.verify_source(evidence.SOURCE_COMMIT, root, manifest[:-1], self.root)
            (root / training).write_bytes(b"CHANGED = True\n")
            with self.assertRaisesRegex(ValueError, "frozen Git"):
                evidence.verify_source(evidence.SOURCE_COMMIT, root, manifest, self.root)

    def test_cli_uses_explicit_directories_receipt_and_create_only_output(self):
        manifest, receipt, output = self.root / "manifest.json", self.root / "receipt.json", self.root / "analysis.json"
        write_json(manifest, [])
        write_json(receipt, {"source_commit": evidence.SOURCE_COMMIT, "protocol": self.protocol})
        arguments = ["--case-dirs", *map(str, self.directories), "--source-commit", evidence.SOURCE_COMMIT,
                     "--source-manifest", str(manifest), "--snapshot-root", str(self.root), "--receipt", str(receipt), "--output", str(output)]
        with patch.object(evidence, "verify_source", return_value=self.protocol):
            self.assertEqual(evidence.main(arguments), 0)
            self.assertEqual(evidence.load_json(output)["evidence_status"], "valid")
            self.assertIsNone(evidence.load_json(output)["collection_runtime_seconds"])
            with self.assertRaises(FileExistsError):
                evidence.main(arguments)
            (self.directories[0] / "result.json").unlink()
            write_json(receipt, {"source_commit": evidence.SOURCE_COMMIT, "protocol": self.protocol, "mode": "development"})
            incomplete_output = self.root / "incomplete_analysis.json"
            self.assertEqual(evidence.main(arguments[:-1] + [str(incomplete_output)]), 2)
            self.assertEqual(evidence.load_json(incomplete_output)["evidence_status"], "incomplete")
            self.assertEqual(evidence.load_json(incomplete_output)["source_identity"]["status"], "verified_against_local_git")


if __name__ == "__main__":
    unittest.main()
