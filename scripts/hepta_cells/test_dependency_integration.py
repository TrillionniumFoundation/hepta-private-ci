"""Exercise the checked-in temporal dependency through the real Cell owner."""

from pathlib import Path
import json
import math
import tempfile
import unittest

import numpy as np

from .bundle import Bundle, OPTIONAL, REQUIRED
from .component_types import Partition, digest
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .population import CellSpec, LINEAGES, PopulationPlan
from .semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SharedSemanticPool,
)
from .semantic_component import SemanticComponent, semantic_bundle


class DependencyIntegrationTests(unittest.TestCase):
    def test_cfc_uses_stable_coarsened_objective(self):
        from .cfc import CfCModel

        cases = [
            ([40.0, 0.0], [[True, False]], None, 40.0),
            ([1e16 + 4.0, 1e16], [[True, False]], None, 4.0),
            ([0.0, 0.0], [[True, False]] * 2, [1e308, 1e308], 0.0),
        ]
        for logits, labels, weights, margin in cases:
            with self.subTest(logits=logits, weights=weights):
                model = CfCModel("cfc", 1, 1, 2, 1, 31)
                for parameter in model.params.values():
                    parameter.fill(0.0)
                model.params["by"][:] = logits
                batch = len(labels)
                loss, gradients = model.loss_and_grads(
                    np.zeros((batch, 1, 1)),
                    np.zeros((batch, 1)),
                    labels,
                    sample_weights=weights,
                )
                tail = math.exp(-margin)
                gradient = tail / (1.0 + tail)
                self.assertTrue(math.isclose(loss, math.log1p(tail), rel_tol=1e-12))
                np.testing.assert_allclose(
                    gradients["by"], [-gradient, gradient], rtol=1e-12, atol=0
                )

    def exercise_population(self, *, temporal):
        binding = SemanticBinding(*(digest(name) for name in REQUIRED[:5]))
        calls = []

        def encode(inputs):
            calls.append(len(inputs))
            return np.asarray(inputs, dtype=np.float64)

        pool = SharedSemanticPool()
        pool.register_backend(
            CallableFeatureBackend(binding, 2, encode, lambda: binding.base)
        )
        components, specs, inputs = {}, [], {}
        for lineage in LINEAGES:
            cell_id = lineage.lower()
            if lineage in ("PERC", "MEM", "VERIFY"):
                cell = SemanticCell(
                    cell_id,
                    binding,
                    LocalHead(np.eye(2), np.zeros(2)),
                    LocalObjective("cross_entropy", 2, "fixture-class"),
                )
                component = SemanticComponent(
                    pool, cell, semantic_bundle(cell, f"artifact:{cell_id}")
                )
                family, kernel = "shared_semantic", "shared_head"
                payload = {"inputs": [[1.0, -0.5]]}
            elif temporal and lineage in ("PRED", "CTRL", "ACT"):
                from .temporal import TemporalConfig, TemporalKernel
                from .temporal_component import TemporalComponent

                model = TemporalKernel(cell_id, TemporalConfig(2, 1, 2, 2))
                fields = {name: digest(name) for name in REQUIRED}
                fields.update({name: None for name in OPTIONAL})
                fields.update(
                    base=model.kernel_sha256,
                    heads=model.heads_sha256,
                    composition=model.config.sha256,
                )
                component = TemporalComponent(
                    model, Bundle(f"artifact:{cell_id}", 1, fields), "run:one"
                )
                family, kernel = "stateful_temporal", "gru"
                payload = {
                    "operation": "observe",
                    "cursor": 0,
                    "observation": [1.0, -0.5],
                }
            else:
                component = NumericAlgorithm("dot", digest(cell_id))
                family, kernel = "deterministic", "numerical"
                payload = {"left": [2.0, 3.0], "right": [4.0, 5.0]}
            components[cell_id], inputs[cell_id] = component, payload
            specs.append(
                CellSpec(
                    cell_id,
                    lineage,
                    family,
                    kernel,
                    component.identity.digest,
                    f"objective:{cell_id}",
                )
            )
        plan = PopulationPlan("principal:test", "agent:test", tuple(specs))
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "population.sqlite"
            owner = CellOwner(database, population=plan)
            receipts, states = {}, {}
            try:
                for spec in plan.cells:
                    partition = Partition(
                        plan.principal_id, plan.agent_id, spec.cell_id, "run:one"
                    )
                    component = components[spec.cell_id]
                    owner.create(partition, component, budget=spec.budget)
                    receipt = owner.step(
                        partition, component, "request:one", inputs[spec.cell_id]
                    )
                    self.assertEqual(
                        (
                            receipt["status"],
                            receipt["state_applied"],
                            receipt["requires_recovery"],
                        ),
                        ("committed", True, False),
                    )
                    state = json.loads(
                        owner.db.execute(
                            "SELECT state FROM cells WHERE partition=?",
                            (partition.digest,),
                        ).fetchone()["state"]
                    )
                    if spec.family == "shared_semantic":
                        self.assertEqual(receipt["output"]["logits"], [[1.0, -0.5]])
                        self.assertEqual(
                            state,
                            dict(
                                cell_id=spec.cell_id,
                                bundle_digest=component.identity.bundle_digest,
                                partition=partition.digest,
                                steps=1,
                                observations=1,
                            ),
                        )
                    elif spec.family == "stateful_temporal":
                        self.assertEqual(
                            (receipt["output"]["cursor"], state["cursor"]), (1, 1)
                        )
                    else:
                        self.assertEqual(receipt["output"], {"value": 23.0})
                        self.assertEqual(state, {"calls": 1})
                    receipts[spec.cell_id], states[spec.cell_id] = receipt, state
            finally:
                owner.close()
            before = list(calls)
            owner = CellOwner(database)
            try:
                self.assertEqual(owner.population_plan, plan)
                for spec in plan.cells:
                    partition = Partition(
                        plan.principal_id, plan.agent_id, spec.cell_id, "run:one"
                    )
                    self.assertEqual(
                        owner.step(
                            partition,
                            components[spec.cell_id],
                            "request:one",
                            inputs[spec.cell_id],
                        ),
                        receipts[spec.cell_id],
                    )
                    self.assertEqual(owner.status(partition)["sequence"], 1)
                    self.assertEqual(
                        json.loads(
                            owner.db.execute(
                                "SELECT state FROM cells WHERE partition=?",
                                (partition.digest,),
                            ).fetchone()["state"]
                        ),
                        states[spec.cell_id],
                    )
            finally:
                owner.close()
            self.assertEqual(calls, before)
            self.assertEqual(calls, [1, 1, 1])

    def test_non_temporal_population_executes_and_cold_replays(self):
        self.exercise_population(temporal=False)

    def test_mixed_population_executes_and_cold_replays(self):
        self.exercise_population(temporal=True)

    def test_temporal_gradients_and_optimizer_restore(self):
        from .temporal import TemporalConfig, TemporalKernel
        from .temporal_qualification import check_temporal_gradients

        rng = np.random.default_rng(41)
        episodes = rng.normal(size=(4, 3, 3))
        episodes[:, :, -1] = rng.uniform(0.1, 1.0, (4, 3))
        actions = rng.normal(size=(4, 1))
        allowed = np.eye(2, dtype=bool)[[0, 1, 0, 1]]
        allowed[-1] = True
        for kind in ("gru", "diag_ssm", "cfc"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                config = TemporalConfig(3, 1, 2, hidden_dim=2, kind=kind)
                parent = TemporalKernel("prediction", config)
                initial = parent.weights_sha256, parent.optimizer_sha256
                candidate, receipt = parent.train_candidate(
                    episodes, actions, allowed, updates=4
                )
                self.assertEqual(receipt["validated_updates"], 4)
                self.assertNotEqual(candidate.weights_sha256, initial[0])
                self.assertEqual(
                    (parent.weights_sha256, parent.optimizer_sha256), initial
                )
                audit = check_temporal_gradients(candidate, episodes, actions, allowed)
                self.assertTrue(audit["passed"], audit)
                state = candidate.initial_state("episode:one")
                state = candidate.observe(
                    state, episodes[0, 0], episode_id="episode:one", cursor=0
                )
                checkpoint = Path(directory) / "model.npz"
                checksum = candidate.checkpoint(checkpoint, state)
                restored, restored_state = TemporalKernel.restore_checkpoint(
                    checkpoint,
                    expected_sha256=checksum,
                    cell_id="prediction",
                    config=config,
                )
                self.assertEqual(restored_state, state)
                self.assertEqual(
                    (restored.weights_sha256, restored.optimizer_sha256),
                    (candidate.weights_sha256, candidate.optimizer_sha256),
                )
                np.testing.assert_array_equal(
                    restored.predict(
                        restored_state, actions[0], episode_id="episode:one"
                    ),
                    candidate.predict(state, actions[0], episode_id="episode:one"),
                )
                first, _ = candidate.train_candidate(episodes, actions, allowed)
                second, _ = restored.train_candidate(episodes, actions, allowed)
                self.assertEqual(
                    (first.weights_sha256, first.optimizer_sha256),
                    (second.weights_sha256, second.optimizer_sha256),
                )


if __name__ == "__main__":
    unittest.main()
