"""Actual independent SQLite/model runs preserve outcomes under two workers."""

import json
from pathlib import Path
import tempfile
import unittest

from .joint_continual_study import fit_cases


class JointParallelExecutionTests(unittest.TestCase):
    def test_parallel_training_keeps_models_decisions_and_dense_costs(self):
        protocol = (
            Path(__file__).resolve().parents[2]
            / "research/seven_cell_audit_20261219/joint_continual_protocol.json"
        )
        p = json.loads(protocol.read_text())
        p.update(
            batches_per_phase=1,
            episode_length=2,
            hidden_dim=2,
            warmup_rows=4,
            train_rows=2,
            gate_rows=4,
            confirmation_rows=4,
            warmup_steps=2,
            mem_steps=1,
            pred_steps=1,
        )
        with tempfile.TemporaryDirectory() as directory:
            results = []
            for workers in (1, 2):
                root = Path(directory) / str(workers)
                root.mkdir()
                cases = fit_cases(p, p["development_seeds"], [1], root, workers)
                values = []
                for case in cases:
                    trace = json.loads(
                        (case["root"] / "TRAINING_TRACE.json").read_text()
                    )
                    values.append(
                        dict(
                            seed=case["seed"],
                            rho=case["rho"],
                            models=[
                                {
                                    key: model[key]
                                    for key in (
                                        "name",
                                        "identities",
                                        "optimizer_sha256",
                                    )
                                }
                                for model in case["models"]
                            ],
                            arms={
                                arm: dict(
                                    costs=record["costs"],
                                    events=[e["evaluation"] for e in record["events"]],
                                    online=record["pre_feedback_margins"],
                                    retained=record["retained_owner_rows"],
                                )
                                for arm, record in trace["arms"].items()
                            },
                        )
                    )
                    self.assertFalse(list(case["root"].glob("confirmation-*")))
                    self.assertFalse((case["root"] / "CONFIRMATION.json").exists())
                results.append(values)
            self.assertEqual(results[0], results[1])


if __name__ == "__main__":
    unittest.main()
