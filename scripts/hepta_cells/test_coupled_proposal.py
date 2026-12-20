"""Independent numerical and owner checks; no confirmation-study outcomes."""

import copy
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

import numpy as np
from hepta_pred1.models import KINDS, Model, coarsened_nll_and_gradient

from .component_types import digest
from .coupled_proposal import propose_coupled, update_rules
from .joint_continual_support import StudyOwner, initial_pair, panel, propose
from .semantic import LocalHead
from .temporal import TrainingAttemptError, _digest_arrays


def protocol():
    return {
        "hidden_dim": 2,
        "episode_length": 3,
        "train_rows": 5,
        "warmup_rows": 5,
        "warmup_steps": 2,
        "mem_steps": 2,
        "pred_steps": 3,
        "mem_learning_rate": 0.1,
        "pred_learning_rate": 0.01,
        "gradient_clip": 5.0,
        "feedback_delay_batches": 2,
        "correlations": [-0.6, 0.0, 0.6],
    }


def fixture():
    p, seed = protocol(), 736145
    warm = panel(p, seed, 1, 0, 0, "warmup", p["warmup_rows"])
    pair, _ = propose(
        initial_pair(p, seed), warm, p, "test:warmup", defaultdict(int), warmup=True
    )
    data = panel(p, seed, 1, 1, 0, "train", p["train_rows"], clock=2)
    return p, pair, data


def model_snapshot(model):
    return dict(
        steps=model.steps,
        **{
            group: {k: a.copy() for k, a in getattr(model, group).items()}
            for group in ("params", "m", "v")
        },
    )


class CoupledProposalTests(unittest.TestCase):
    def assert_model_equal(self, model, expected):
        self.assertEqual(model.steps, expected["steps"])
        for group in ("params", "m", "v"):
            self.assertEqual(set(getattr(model, group)), set(expected[group]))
            for key, value in getattr(model, group).items():
                np.testing.assert_array_equal(
                    value, expected[group][key], err_msg=group + "/" + key
                )

    def test_fixed_peer_gradient_matches_finite_difference_on_every_gru_parameter(self):
        rng = np.random.default_rng(736146)
        model = Model("gru", 2, 1, 2, 2, 736147)
        x, action = rng.normal(size=(3, 3, 2)), rng.normal(size=(3, 1))
        peer = rng.normal(size=(3, 2))
        before_peer = peer.copy()
        allowed, weights = np.eye(2, dtype=bool)[[0, 1, 1]], np.array([1.0, 0.5, 2.0])
        _, gradients = model.loss_and_grads(
            x, action, allowed, weights, logit_offset=peer
        )
        checked = 0
        for key, values in model.params.items():
            for index in np.ndindex(values.shape):
                original, epsilon = values[index], 1e-6
                values[index] = original + epsilon
                plus = coarsened_nll_and_gradient(
                    model.forward(x, action) + peer, allowed, weights
                )[0]
                values[index] = original - epsilon
                minus = coarsened_nll_and_gradient(
                    model.forward(x, action) + peer, allowed, weights
                )[0]
                values[index] = original
                numeric = (plus - minus) / (2 * epsilon)
                self.assertAlmostEqual(
                    gradients[key][index],
                    numeric,
                    delta=2e-7 + 2e-5 * abs(numeric),
                    msg=f"{key}/{index}",
                )
                checked += 1
        self.assertEqual(checked, model.parameter_count)
        np.testing.assert_array_equal(peer, before_peer)

    def test_zero_offset_preserves_all_four_existing_kernels_and_adam(self):
        rng = np.random.default_rng(736148)
        x, action = rng.normal(size=(3, 3, 2)), rng.normal(size=(3, 1))
        allowed = np.eye(2, dtype=bool)[[0, 1, 0]]
        for kind in KINDS:
            with self.subTest(kind=kind):
                old = Model(kind, 2, 1, 2, 2, 736149)
                old.fit_step(x, action, allowed)
                added = copy.deepcopy(old)
                loss, gradient = old.loss_and_grads(x, action, allowed)
                other_loss, other_gradient = added.loss_and_grads(
                    x, action, allowed, logit_offset=np.zeros((3, 2))
                )
                self.assertEqual(loss, other_loss)
                for key in gradient:
                    np.testing.assert_array_equal(gradient[key], other_gradient[key])
                self.assertEqual(
                    old.fit_step(x, action, allowed),
                    added.fit_step(x, action, allowed, logit_offset=np.zeros((3, 2))),
                )
                self.assert_model_equal(added, model_snapshot(old))

    def test_unknown_labels_with_peer_do_not_consume_existing_adam_momentum(self):
        rng = np.random.default_rng(736150)
        model = Model("gru", 2, 1, 2, 2, 736151)
        x, action = rng.normal(size=(3, 3, 2)), rng.normal(size=(3, 1))
        model.fit_step(x, action, np.eye(2, dtype=bool)[[0, 1, 1]])
        self.assertTrue(any(np.count_nonzero(a) for a in model.m.values()))
        before = model_snapshot(model)
        value = model.fit_step(
            x, action, np.ones((3, 2), dtype=bool), logit_offset=rng.normal(size=(3, 2))
        )
        self.assertEqual(value, 0.0)
        self.assert_model_equal(model, before)

    def test_updated_mem_is_actual_pred_peer_with_inherited_adam_and_unmodified_parents(
        self,
    ):
        p, pair, data = fixture()
        mem, pred = pair
        parents = [c.identity.digest for c in pair]
        before_model = model_snapshot(pred.kernel._model)
        before_head = [a.copy() for a in mem._cell.head.arrays]
        self.assertEqual(before_model["steps"], 2)
        features, episodes, labels = (
            data[k] for k in ("features", "episodes", "labels")
        )
        actions, allowed = np.zeros((len(labels), 1)), np.eye(2, dtype=bool)[labels]
        q0 = pred.kernel._model.forward(episodes, actions)
        head = LocalHead(mem._cell.head.first, mem._cell.head.bias)
        for _ in range(p["mem_steps"]):
            _, gradient = coarsened_nll_and_gradient(
                head.predict(features) + q0, allowed
            )
            head = head.gradient_step(features, gradient, p["mem_learning_rate"])
        meter = defaultdict(int)
        candidate, receipt = propose_coupled(pair, data, p, "test:coupled", meter)
        for actual, wanted in zip(candidate[0]._cell.head.arrays, head.arrays):
            # Independently evaluated CE uses a different stable expression.
            np.testing.assert_allclose(actual, wanted, rtol=1e-14, atol=1e-16)
        peer = candidate[0]._cell.head.predict(features)
        expected, stale = (
            copy.deepcopy(pred.kernel._model),
            copy.deepcopy(pred.kernel._model),
        )
        for _ in range(p["pred_steps"]):
            expected.fit_step(
                episodes,
                actions,
                allowed,
                lr=p["pred_learning_rate"],
                clip=p["gradient_clip"],
                logit_offset=peer,
            )
            stale.fit_step(
                episodes,
                actions,
                allowed,
                lr=p["pred_learning_rate"],
                clip=p["gradient_clip"],
                logit_offset=mem._cell.head.predict(features),
            )
        self.assert_model_equal(candidate[1].kernel._model, model_snapshot(expected))
        self.assertTrue(
            any(
                not np.array_equal(v, stale.params[k])
                for k, v in expected.params.items()
            )
        )
        self.assert_model_equal(pred.kernel._model, before_model)
        for actual, before in zip(mem._cell.head.arrays, before_head):
            np.testing.assert_array_equal(actual, before)
        self.assertEqual([c.identity.digest for c in pair], parents)
        for group in ("params", "m", "v"):
            for key, value in getattr(candidate[1].kernel._model, group).items():
                self.assertFalse(
                    np.shares_memory(value, getattr(pred.kernel._model, group)[key])
                )
        self.assertEqual(receipt["mem_peer"]["identity"], parents[1])
        self.assertEqual(
            receipt["mem_peer"]["logits_sha256"], _digest_arrays({"offset": q0})
        )
        self.assertEqual(receipt["pred_peer"]["identity"], candidate[0].identity.digest)
        self.assertEqual(
            receipt["pred_peer"]["logits_sha256"], _digest_arrays({"offset": peer})
        )
        self.assertEqual(receipt["candidate"], [c.identity.digest for c in candidate])
        self.assertEqual(
            receipt["candidate_optimizer"], candidate[1].kernel.optimizer_sha256
        )
        for index, name in enumerate(("mem", "pred")):
            lineage = candidate[index].bundle.training_lineage
            self.assertEqual(lineage["update_rule"], update_rules(p)[name])
            self.assertEqual(
                lineage["dataset"],
                digest([receipt["training_data"], receipt[name + "_peer"]]),
            )
        self.assertEqual(receipt["status"], "completed_candidate_only")
        self.assertEqual(
            (receipt["completed_mem_steps"], receipt["completed_pred_steps"]), (2, 3)
        )
        # n=5, t=3, h=2: 680 peer-forward + 6*110 MEM + 3*1595 PRED.
        self.assertEqual(receipt["reserved_dense_mac"], 6125)
        self.assertEqual(receipt["completed_dense_mac"], 6125)
        self.assertEqual(meter["training_reserved_dense_mac"], 6125)
        self.assertEqual(meter["training_dense_mac"], 6125)

    def test_profile_mismatch_fails_before_work_and_execution_failure_retains_reservation(
        self,
    ):
        p, pair, data = fixture()
        before = model_snapshot(pair[1].kernel._model)
        cases = [
            (dict(p, hidden_dim=3), data, 0),
            (p, dict(data, episodes=np.full_like(data["episodes"], np.nan)), 680),
        ]
        for settings, batch, reserved in cases:
            with self.subTest(reserved=reserved):
                meter = defaultdict(int)
                with self.assertRaises(TrainingAttemptError) as caught:
                    propose_coupled(pair, batch, settings, "test:invalid", meter)
                receipt = caught.exception.receipt
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["reserved_dense_mac"], reserved)
                self.assertIsNone(receipt["completed_dense_mac"])
                self.assertEqual(meter["training_dense_mac"], 0)
                self.assertEqual(meter["training_reserved_dense_mac"], reserved)
                self.assert_model_equal(pair[1].kernel._model, before)

    def test_explicit_rule_reaches_real_owner_group_adoption(self):
        p, pair, data = fixture()
        with tempfile.TemporaryDirectory() as directory:
            study = StudyOwner(
                Path(directory) / "owner.sqlite", pair, p, update_rules=update_rules(p)
            )
            try:
                source, partitions = study.observe(pair, data)
                candidate, _ = propose_coupled(
                    source, data, p, "test:adopt", study.meter
                )
                evaluation = {"arm": "joint", "scope": "functional fixture only"}
                selected, adoption = study.adopt(
                    source, candidate, partitions, [0, 1], evaluation
                )
                self.assertEqual(
                    [c.identity.digest for c in selected],
                    [c.identity.digest for c in candidate],
                )
                self.assertEqual(adoption["consumed"], 16)
                self.assertEqual(len(adoption["receipts"]), 1)
                versions = {
                    r["cell_id"]: r["identity"]
                    for r in study.owner.population_snapshot()["versions"]
                }
                self.assertEqual(
                    [versions[n] for n in ("mem", "pred")],
                    [c.identity.digest for c in candidate],
                )
            finally:
                study.owner.close()


if __name__ == "__main__":
    unittest.main()
