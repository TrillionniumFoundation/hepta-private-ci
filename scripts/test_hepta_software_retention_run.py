"""Exercise real runner wiring with explicitly synthetic contract fixtures."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from hepta_cells.software_retention_run import run


def fixtures(root):
    identity = dict(
        model_repository="fixture/not-a-model-run",
        model_revision="a" * 40,
        weight_files={"fixture.safetensors": "b" * 64},
        tokenizer_sha256="c" * 64,
        prompt_template_sha256="d" * 64,
        backend_sha256="e" * 64,
        hidden_layer=-1,
        normalization="fixture float64 identity values",
    )
    for split, seed in (("train", 771), ("development", 887)):
        rng = np.random.default_rng(seed)
        rows = []
        for task, axis in zip(("numeric", "sequence", "text"), range(3)):
            for i in range(8):
                features = rng.normal(size=4)
                rows.append(
                    dict(
                        schema="hepta.software-feature.v1",
                        task_id=f"{split}-{task}-{i}",
                        source_group=f"fixture-{split}-{task}-{i // 2}",
                        split=split,
                        context=task,
                        encoder_identity=identity,
                        feature_operation_id=f"feature-{split}-{task}-{i}",
                        outcome_operation_id=f"outcome-{split}-{task}-{i}",
                        evidence_sha256="f" * 64,
                        features=features.tolist(),
                        target=[float(features[axis] > 0)],
                    )
                )
        (root / f"{split}.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows)
        )
    original = (
        Path(__file__).parents[1]
        / "qualification/cell-retention-closure-20261207/SOFTWARE_DEVELOPMENT_PROTOCOL_v1.json"
    )
    protocol = json.loads(original.read_text())
    protocol.update(
        purpose="Synthetic contract fixture only",
        source_archive_sha256="1" * 64,
        common_phase_dense_mac_limit=1000000,
        max_accepted_updates_per_proposal=8,
    )
    (root / "protocol.json").write_text(json.dumps(protocol))


class RealSoftwareRunnerTests(unittest.TestCase):
    def test_independent_selector_checkpoint_budget_and_cold_use(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixtures(root)
            result = run(
                root / "train.jsonl",
                root / "development.jsonl",
                root / "protocol.json",
                root / "out",
            )
            self.assertTrue(all(result["ordinary_selector_exact_reexecution"].values()))
            self.assertFalse(result["confirmation_opened"])
            self.assertFalse(result["efficacy_accepted"])
            arms = {row["arm"]: row for row in result["arms"]}
            self.assertEqual(
                arms["fixed_private"]["final_development"],
                arms["monolith"]["final_development"],
            )
            for arm in arms.values():
                for phase in arm["phases"]:
                    record = json.loads(
                        (
                            root
                            / "out"
                            / arm["arm"]
                            / f"phase-{phase['phase']}"
                            / "PHASE.json"
                        ).read_text()
                    )
                    self.assertTrue(record["training_state_readback_equal"])
                    self.assertLessEqual(record["dense_mac"], record["dense_mac_limit"])
                    self.assertLessEqual(record["parameters"], record["parameter_cap"])
            for arm in ("fixed_private", "monolith"):
                self.assertTrue(arms[arm]["next_use"]["fresh_predictions_equal"])
                self.assertEqual(arms[arm]["next_use"]["cold_replay_encoder_calls"], 0)
                self.assertEqual(arms[arm]["next_use"]["fresh_encoder_calls"], 3)
            self.assertTrue((root / "out/MANIFEST.json").is_file())

    def test_confirmation_cannot_enter_development_slot(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixtures(root)
            path = root / "development.jsonl"
            path.write_text(
                path.read_text().replace(
                    '"split": "development"', '"split": "confirmation"'
                )
            )
            with self.assertRaisesRegex(ValueError, "confirmation"):
                run(root / "train.jsonl", path, root / "protocol.json", root / "out")
            self.assertFalse((root / "out/RESULT.json").exists())

    def test_joint_optimizer_and_train_only_ridge_restore_end_to_end(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixtures(root)
            original = (
                Path(__file__).parents[1]
                / "qualification/cell-retention-closure-20261207/SOFTWARE_DEVELOPMENT_PROTOCOL_v2.json"
            )
            protocol = json.loads(original.read_text())
            protocol.update(
                purpose="Synthetic contract fixture only",
                source_archive_sha256="1" * 64,
                common_phase_dense_mac_limit=1000000,
                max_accepted_updates_per_proposal=8,
            )
            protocol["dual_ridge_reference"]["relative_lambdas"] = [0.01, 1.0]
            (root / "protocol.json").write_text(json.dumps(protocol))
            result = run(
                root / "train.jsonl",
                root / "development.jsonl",
                root / "protocol.json",
                root / "out",
            )
            self.assertTrue(all(result["ordinary_selector_exact_reexecution"].values()))
            ridge = result["ordinary_dual_ridge"]
            self.assertTrue(ridge["next_use"]["fresh_predictions_equal"])
            self.assertTrue(
                all(
                    row["state_readback_equal"] and row["old_functions_equal"]
                    for row in ridge["phases"]
                )
            )
            self.assertTrue(
                all(
                    row["dense_mac"] <= row["dense_mac_limit"]
                    for row in ridge["phases"]
                )
            )
            self.assertEqual(
                ridge["forgetting"], {t: 0.0 for t in ("numeric", "sequence", "text")}
            )

    def test_readout_reuse_and_three_way_ordinary_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixtures(root)
            original = (
                Path(__file__).parents[1]
                / "qualification/cell-retention-closure-20261207/SOFTWARE_DEVELOPMENT_PROTOCOL_v3.json"
            )
            protocol = json.loads(original.read_text())
            protocol.update(
                purpose="Synthetic contract fixture only",
                source_archive_sha256="1" * 64,
                common_phase_dense_mac_limit=1000000,
                max_accepted_updates_per_proposal=8,
                ridge_reference_reuse=None,
            )
            (root / "protocol.json").write_text(json.dumps(protocol))
            result = run(
                root / "train.jsonl",
                root / "development.jsonl",
                root / "protocol.json",
                root / "out",
            )
            self.assertTrue(all(result["ordinary_selector_exact_reexecution"].values()))
            arms = {row["arm"]: row for row in result["arms"]}
            reused = arms["shared_readout"]
            self.assertEqual(reused["parameters"], 4 + 2 * 3)
            self.assertEqual(
                reused["forgetting"], {t: 0.0 for t in ("numeric", "sequence", "text")}
            )
            self.assertTrue(reused["next_use"]["fresh_predictions_equal"])
            for index in (2, 3):
                record = json.loads(
                    (
                        root / "out/shared_readout" / f"phase-{index}/PHASE.json"
                    ).read_text()
                )
                self.assertTrue(
                    record["proposals"]["fit"]["readout_basis_and_old_heads_equal"]
                )
                selected = json.loads(
                    (root / "out/adaptive" / f"phase-{index}/PHASE.json").read_text()
                )
                self.assertEqual(len(selected["proposals"]), 3)
                self.assertTrue(
                    selected["proposals"]["frozen_shared_basis_new_readout"][
                        "readout_basis_and_old_heads_equal"
                    ]
                )
                self.assertLessEqual(selected["dense_mac"], selected["dense_mac_limit"])


if __name__ == "__main__":
    unittest.main()
