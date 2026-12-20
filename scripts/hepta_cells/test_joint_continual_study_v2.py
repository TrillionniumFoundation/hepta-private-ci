"""Small real pipeline wiring test with explicitly reduced work, not science."""

from collections import defaultdict
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .component_types import digest
from .joint_continual_evidence_v2 import verify_fit
from .joint_continual_study_v2 import confirm_retained, fit_case
from .joint_continual_support import combinations
from .population_closure import write_json


class StudyV2Tests(unittest.TestCase):
    def test_real_four_trajectories_replay_gates_and_keep_pending_labels_out_of_fit(
        self,
    ):
        path = (
            Path(__file__).resolve().parents[2]
            / "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
        )
        p = dict(
            json.loads(path.read_text()),
            batches_per_phase=1,
            feedback_delay_batches=1,
            episode_length=2,
            hidden_dim=2,
            warmup_rows=3,
            train_rows=2,
            gate_rows=3,
            confirmation_rows=4,
            warmup_steps=1,
            mem_steps=1,
            pred_steps=1,
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case = fit_case(p, 105, 1, root / "mechanism-only")
            verify_fit(case)
            trace = json.loads((case["root"] / "TRAINING_TRACE.json").read_text())
            index = json.loads((case["root"] / "fit-panels/INDEX.json").read_text())
            self.assertEqual(len(index["panels"]), 12)
            self.assertFalse((case["root"] / "fit-panels/train-3.npz").exists())
            self.assertFalse(list(case["root"].glob("confirmation-*.npz")))
            self.assertFalse(list(case["root"].rglob("*.sqlite-wal")))
            with np.load(
                case["root"] / "fit-panels/old.npz", allow_pickle=False
            ) as archive:
                old = dict(archive)
            for arm in ("sequential", "joint", "enumeration"):
                run = case["arms"][arm]
                self.assertEqual(len(run["rounds"]), 3)
                for batch, (_, source, candidate) in enumerate(run["rounds"]):
                    event = trace["arms"][arm]["events"][batch]
                    with np.load(
                        case["root"] / f"fit-panels/gate-{batch}.npz",
                        allow_pickle=False,
                    ) as archive:
                        gate = dict(archive)
                    for data, key in ((old, "old"), (gate, "current_task")):
                        recomputed = combinations(
                            source, candidate, data, p, defaultdict(int), "test"
                        )
                        np.testing.assert_allclose(
                            recomputed["nll"],
                            event["evaluation"][key]["nll"],
                            rtol=0,
                            atol=1e-14,
                        )
                    self.assertEqual(
                        sum(event["training_operator_costs"].values()),
                        event["cost_delta"]["training_dense_mac"],
                    )
                    self.assertEqual(
                        sum(event["gate_operator_costs"].values()),
                        event["cost_delta"]["gate_dense_mac"],
                    )
                    self.assertEqual(event["evaluation"]["tick"], batch + 1)
            value = dict(
                cases=[dict(seed=105, rho=1, models=case["models"])],
                fit_artifacts=[
                    dict(seed=105, rho=1, sha256=case["fit_evidence_sha256"])
                ],
                protocol_digest=digest(p),
            )
            wrong = root / "WRONG_SEAL.json"
            write_json(wrong, dict(value, protocol_digest="0" * 64))
            with patch(
                "hepta_cells.joint_continual_study.panel",
                side_effect=AssertionError("unsealed label access"),
            ):
                with self.assertRaisesRegex(ValueError, "seal differs"):
                    confirm_retained(case, p, wrong)
            seal = root / "SEALED_MODELS.json"
            write_json(seal, value)
            report = confirm_retained(case, p, seal)
            self.assertEqual(set(report["arms"]), set(p["arms"]))
            self.assertTrue(
                (case["root"] / "postseal-panels/prequential-3.npz").exists()
            )
            self.assertFalse((case["root"] / "fit-panels/train-3.npz").exists())
            verify_fit(case)


if __name__ == "__main__":
    unittest.main()
