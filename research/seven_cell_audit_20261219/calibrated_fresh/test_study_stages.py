"""Cold-process integration on one explicitly isolated non-study seed."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from calibration_stage import calibrate
from confirmation_stage import confirm
from fit_stage import fit
from study_evidence import protocol, sha

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[2]


def fixture_protocol():
    value = json.loads((HERE / "protocol.json").read_text())
    value["base_fit_protocol"]["seeds"] = [82581]
    value["base_fit_protocol"]["correlations"] = [-0.6]
    return value


def fixture_loader(path):
    value = json.loads(Path(path).read_text())
    if value != fixture_protocol():
        raise ValueError("this test-only loader admits exactly the isolated fixture")
    return value


def worker(stage, output, candidate=None, calibration=None):
    # The production CLI never installs these test-only loader replacements.
    with (
        patch("fit_stage.protocol", fixture_loader),
        patch("study_models.protocol", fixture_loader),
    ):
        if stage == "fit":
            fit(output.parent / "FIXTURE_PROTOCOL.json", output, 1)
        elif stage == "calibrate":
            calibrate(output, candidate)
        else:
            confirm(output, candidate, calibration)


class StudyStageTests(unittest.TestCase):
    def run_worker(self, stage, output, *pins, succeeds=True):
        env = dict(
            os.environ,
            PYTHONPATH=os.pathsep.join((str(REPOSITORY / "scripts"), str(HERE))),
        )
        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "fixture-stage",
                stage,
                str(output),
                *pins,
            ],
            check=False,
            cwd=REPOSITORY,
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
        )
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_complete_cold_stages_external_pins_replay_and_frozen_probabilities(self):
        with tempfile.TemporaryDirectory(
            prefix="hepta-calibration-fixture-"
        ) as directory:
            parent, key = Path(directory), "82581-0"
            path = parent / "FIXTURE_PROTOCOL.json"
            path.write_text(json.dumps(fixture_protocol()))
            # An isolated fixture cannot accidentally pass the formal protocol loader.
            with self.assertRaises(ValueError):
                protocol(path)
            output = parent / "actual"
            self.run_worker("fit", output)
            candidate = sha(output / "CANDIDATE_SEAL.json")
            fit_record = json.loads((output / "CANDIDATE_SEAL.json").read_text())
            self.assertEqual(len(fit_record["cases"]), 1)
            self.assertEqual(len(fit_record["cases"][0]["raw"]["models"]), 7)
            before = {
                str(p.relative_to(output / "raw")): sha(p)
                for p in (output / "raw").rglob("*")
                if p.is_file()
            }
            self.assertFalse((output / "calibration").exists())
            self.assertFalse((output / "confirmation").exists())

            wrong = parent / "wrong-candidate-pin"
            shutil.copytree(output, wrong)
            self.run_worker("calibrate", wrong, "0" * 64, succeeds=False)
            self.assertEqual(list((wrong / "calibration").rglob("*.npz")), [])
            premature = parent / "missing-calibration-pin"
            shutil.copytree(output, premature)
            self.run_worker("confirm", premature, candidate, "0" * 64, succeeds=False)
            self.assertEqual(list((premature / "confirmation").rglob("*.npz")), [])
            changed = parent / "changed-replay-checkpoint"
            shutil.copytree(output, changed)
            checkpoint = changed / "replay" / key / "PARAMETERS.npz"
            checkpoint.write_bytes(checkpoint.read_bytes() + b"changed-fixture")
            self.run_worker("calibrate", changed, candidate, succeeds=False)
            self.assertEqual(list((changed / "calibration").rglob("*.npz")), [])

            self.run_worker("calibrate", output, candidate)
            calibration = sha(output / "CALIBRATION_SEAL.json")
            calibrated = json.loads((output / "CALIBRATION_SEAL.json").read_text())
            self.assertEqual(calibrated["costs"]["restoration_raw_model_pairs"], 7)
            self.assertEqual(calibrated["costs"]["restoration_replay_models"], 1)
            self.assertFalse((output / "confirmation").exists())
            self.run_worker("confirm", output, candidate, calibration)
            result = json.loads((output / "RESULT.json").read_text())
            self.assertEqual((result["number_cases"], result["sampling_units"]), (1, 1))
            self.assertEqual(result["costs"]["restoration_raw_model_pairs"], 7)
            self.assertEqual(
                len(
                    {
                        row["timing"]["start"]["pid"]
                        for row in (fit_record, calibrated, result)
                    }
                ),
                3,
            )
            self.assertEqual(
                before,
                {
                    str(p.relative_to(output / "raw")): sha(p)
                    for p in (output / "raw").rglob("*")
                    if p.is_file()
                },
            )
            self.assertEqual(sha(output / "CANDIDATE_SEAL.json"), candidate)
            self.assertEqual(sha(output / "CALIBRATION_SEAL.json"), calibration)
            self.check_replay(output, key)
            self.check_scores(output, key, result, calibrated)

    def check_replay(self, output, key):
        xs, ys = [], []
        for name in ("warmup", "train"):
            with np.load(
                output / "raw" / key / "fit-panels" / (name + ".npz"),
                allow_pickle=False,
            ) as saved:
                xs.append(saved["episodes"])
                ys.append(saved["labels"])
        episodes, labels = np.concatenate(xs), np.concatenate(ys)
        x = np.zeros((88, 26))
        for index, episode in enumerate(episodes):
            offset = int(np.argmax(episode[0, 2:])) * 13
            x[index, offset : offset + 13] = [1, *episode[:, :2].flatten()]
        rate, beta = 1 / (np.sum(x * x) / (4 * 88) + 0.1), np.zeros(26)
        for _ in range(256):
            probability = 1 / (1 + np.exp(-(x @ beta)))
            beta -= rate * ((x.T @ (probability - labels)) / 88 + 0.1 * beta)
        with np.load(
            output / "replay" / key / "PARAMETERS.npz", allow_pickle=False
        ) as saved:
            np.testing.assert_allclose(saved["beta"], beta, rtol=3e-13, atol=3e-14)
        record = json.loads((output / "replay" / key / "FIT.json").read_text())
        self.assertEqual(record["costs"]["replay_training_dense_mac"], 1182740)
        self.assertEqual(
            record["costs"]["replay_data_historical_label_rows_revisited"], 64
        )

    def check_scores(self, output, key, result, calibrated):
        with np.load(
            output / "confirmation" / key / "PREDICTIONS.npz", allow_pickle=False
        ) as saved:
            labels = saved["labels"]
            self.assertEqual(labels.shape, (256,))
            np.testing.assert_array_equal(saved["uniform"], np.zeros(256))
            for arm in fixture_protocol()["prediction_arms"]:
                parameters = calibrated["cases"][0]["parameters"][arm]
                self.assertLessEqual(
                    parameters["calibration_nll"], parameters["uniform_nll"]
                )
                np.testing.assert_array_equal(
                    saved["calibrated_" + arm],
                    parameters["alpha"] * saved["raw_" + arm],
                )
                for version in ("raw", "calibrated"):
                    margin = saved[version + "_" + arm]
                    nll = float(
                        np.mean(
                            np.logaddexp(0.0, np.where(labels == 1, -margin, margin))
                        )
                    )
                    probability = 1 / (1 + np.exp(-margin))
                    score = result["mean_scores"][arm][version]
                    self.assertAlmostEqual(score["nll"], nll, places=13)
                    self.assertAlmostEqual(
                        score["brier"], np.mean((probability - labels) ** 2), places=13
                    )
                    self.assertAlmostEqual(
                        score["error"], np.mean((margin > 0) != labels), places=13
                    )
                    confidence = np.maximum(probability, 1 - probability)
                    bin_index = np.minimum((confidence * 10).astype(int), 9)
                    total = 0.0
                    for index in range(10):
                        selected = bin_index == index
                        if np.any(selected):
                            correct = (
                                (margin[selected] > 0) == labels[selected]
                            ).mean()
                            total += selected.mean() * abs(
                                confidence[selected].mean() - correct
                            )
                    self.assertAlmostEqual(score["ece_10bin"], total, places=13)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fixture-stage":
        worker(sys.argv[2], Path(sys.argv[3]), *sys.argv[4:])
    else:
        unittest.main()
