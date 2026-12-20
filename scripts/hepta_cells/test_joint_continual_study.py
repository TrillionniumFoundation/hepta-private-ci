"""Mechanism and multi-phase owner checks; no scientific efficacy assertion."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from collections import defaultdict

import numpy as np

from .joint_continual_study import confirm_case, select
from .joint_continual_support import (
    StudyOwner,
    combinations,
    initial_pair,
    margins,
    panel,
    propose,
    save_pair,
)


class JointContinualTests(unittest.TestCase):
    def setUp(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "research/seven_cell_audit_20261219/joint_continual_protocol.json"
        )
        self.p = json.loads(path.read_text())

    def test_joint_and_strong_sequential_each_have_a_failure_example(self):
        probability = 1 / (1 + np.exp(-1))
        risk = lambda z: float(np.logaddexp(0, z) - probability * z)
        for u, v, joint, sequential in ((3, -2, [0, 1], []), (1, -2, [], [0])):
            gate = [risk(z) for z in (0, u, v, u + v)]
            self.assertEqual(select(gate, [0] * 4, 0, "joint", [0, 1], self.p), joint)
            self.assertEqual(
                select(gate, [0] * 4, 0, "sequential", [0, 1], self.p), sequential
            )
        gate = [risk(z) for z in (0, 1.5, 1.5, 3)]
        self.assertEqual(select(gate, [0] * 4, 0, "sequential", [0, 1], self.p), [0])

    def test_feedback_release_and_confirmation_seal_precede_labels(self):
        args = (self.p, 101, 1, 0, 0, "train", 3)
        hidden = panel(*args, reveal=False)
        self.assertIsNone(hidden["labels"])
        with self.assertRaisesRegex(ValueError, "released"):
            panel(*args, clock=1)
        available = panel(*args, clock=2)
        np.testing.assert_array_equal(hidden["episodes"], available["episodes"])
        with self.assertRaisesRegex(ValueError, "sealing"):
            panel(self.p, 101, 1, 0, 0, "confirmation", 3)

    def test_real_operator_interaction_bound_and_batched_gru_parity(self):
        p = dict(self.p, mem_steps=1, pred_steps=1, hidden_dim=2)
        data = panel(p, 101, 1, 0, 0, "train", 3, clock=2)
        parent = initial_pair(p, 101)
        child, _ = propose(parent, data, p, "test", defaultdict(int))
        result = combinations(parent, child, data, p, defaultdict(int), "test")
        self.assertLessEqual(abs(result["interaction"]), result["bound"] + 1e-10)
        kernel = child[1].kernel
        state = kernel.initial_state("parity")
        for cursor, observation in enumerate(data["episodes"][0]):
            state = kernel.observe(
                state, observation, episode_id="parity", cursor=cursor
            )
        logits = kernel.predict(state, [0.0], episode_id="parity")
        _, batch = margins(child, data, p, defaultdict(int), "test")
        self.assertAlmostEqual(batch[0], logits[1] - logits[0], places=12)

    def test_changed_sealed_model_is_rejected_before_confirmation_generation(self):
        pair = initial_pair(self.p, 101)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            models = [save_pair(root, "initial", pair)]
            case = dict(
                seed=101, rho=1, models=models, initial=pair, arms={}, root=root
            )
            seal = root / "SEALED_MODELS.json"
            seal.write_text(
                json.dumps(dict(cases=[dict(seed=101, rho=1, models=models)]))
            )
            pair[1].kernel._model.params["Wh"][0, 0] += 1
            with patch(
                "hepta_cells.joint_continual_study.panel",
                side_effect=AssertionError("unsealed data access"),
            ):
                with self.assertRaises(ValueError):
                    confirm_case(case, self.p, seal)

    def test_real_consumption_across_partial_then_group_adoption(self):
        p = dict(
            self.p,
            train_rows=2,
            episode_length=2,
            hidden_dim=2,
            mem_steps=1,
            pred_steps=1,
        )
        current = initial_pair(p, 101)
        with tempfile.TemporaryDirectory() as directory:
            bridge = StudyOwner(Path(directory) / "owner.sqlite", current, p)
            try:
                for batch, chosen, expected in ((0, [0], 1), (1, [0, 1], 9)):
                    data = panel(p, 101, 1, 0, batch, "train", 2, clock=batch + 2)
                    source, parts = bridge.observe(current, data)
                    candidate, _ = propose(
                        source, data, p, "test:" + str(batch), bridge.meter
                    )
                    current, receipt = bridge.adopt(
                        source,
                        candidate,
                        parts,
                        chosen,
                        dict(
                            arm="joint" if batch else "sequential",
                            purpose="test-only owner authorization",
                        ),
                    )
                    self.assertEqual(receipt["consumed"], expected)
                self.assertEqual(
                    bridge.owner.db.execute(
                        "SELECT count(*) FROM population_consumed"
                    ).fetchone()[0],
                    10,
                )
            finally:
                bridge.owner.close()


if __name__ == "__main__":
    unittest.main()
