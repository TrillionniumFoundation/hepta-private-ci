"""Exercise the checked-in temporal dependency through the real Cell owner."""

from pathlib import Path
import json
import sqlite3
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
    def test_default_plastic_points_adopt_then_serve_in_new_process(self):
        from .component_types import CellError, PendingExecution
        from .population_closure import (
            BUDGET,
            TOTAL,
            PROTOCOL,
            components,
            load_model,
            partition,
            run,
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "closure"
            report = run(root)
            resumed = report["resume"]
            joint = report["evaluation"]["joint"]
            group = report["adoption"]["joint_adoption"]
            self.assertTrue(joint["accepted"])
            self.assertLess(joint["candidate"]["mean_nll"], joint["parent"]["mean_nll"])
            self.assertLessEqual(
                joint["candidate"]["action_errors"], joint["parent"]["action_errors"]
            )
            self.assertEqual(group["qualification"]["evaluation_digest"], digest(joint))
            self.assertEqual(
                joint["local_evaluation_digests"],
                {name: digest(report["evaluation"][name]) for name in ("mem", "pred")},
            )
            self.assertEqual(
                group["qualification"]["source_population_digest"],
                joint["source_snapshot"]["digest"],
            )
            self.assertEqual(
                set(group["checkpoints"]),
                {partition("mem").digest, partition("pred").digest},
            )
            self.assertEqual(
                {
                    row["population"]["logical_epoch"]
                    for row in group["checkpoints"].values()
                },
                {1},
            )
            self.assertEqual(
                (report["max_plastic_cells"], report["plastic_cells"]),
                (2, ["mem", "pred"]),
            )
            self.assertEqual(
                {
                    "old_new_run_rejected": resumed["old_new_run_rejected"],
                    "consumed": resumed["consumed_original_observations"],
                    "tool_invocations": resumed["tool_invocations"],
                    "replays": resumed["receipt_replays_without_new_tool_invocation"],
                    "external_effects": resumed["external_effects"],
                },
                {
                    "old_new_run_rejected": ["mem", "pred"],
                    "consumed": 24,
                    "tool_invocations": {"learn": 2, "act": 1},
                    "replays": 3,
                    "external_effects": 0,
                },
            )
            self.assertEqual(
                len(
                    {
                        report["parent_pid"],
                        resumed["pid"],
                        report["evaluation"]["mem"]["evaluator_pid"],
                    }
                ),
                3,
            )
            self.assertEqual(
                {
                    name: current["epoch"]
                    for name, current in resumed["current"].items()
                },
                {"mem": 3, "pred": 1},
            )
            negative = report["adoption"]["negative_controls"]
            self.assertEqual(
                negative,
                {
                    "mem:unbound_qualification": True,
                    "pred:unbound_qualification": True,
                    "mem:stale_run": "another run has already changed the logical-cell version",
                    "pred:stale_run": "another run has already changed the logical-cell version",
                    "mem:consumed_observations_after_rollback": "not enough unused committed observations for an update",
                },
            )
            attempts = report["adoption"]["learn_attempts"]["mem"]
            self.assertEqual(
                [row["phase"] for row in attempts],
                ["invocation", "readback", "settled"],
            )
            self.assertEqual(
                [row["elapsed_ns"] for row in attempts], [attempts[0]["elapsed_ns"]] * 3
            )
            self.assertEqual(
                resumed["receipts"]["act"]["output"]["recorded_local_action"],
                int(PROTOCOL["fresh_cue"] > 0),
            )
            with sqlite3.connect(root / "owner.sqlite") as db:
                saved_groups = db.execute(
                    "SELECT receipt FROM group_adoptions"
                ).fetchall()
                self.assertEqual([json.loads(row[0]) for row in saved_groups], [group])
                self.assertEqual(
                    db.execute(
                        "SELECT count(*) FROM intents WHERE status='pending'"
                    ).fetchone()[0],
                    0,
                )
                expected_consumed = set()
                for name in ("mem", "pred"):
                    evaluation = report["evaluation"][name]
                    self.assertTrue(evaluation["accepted"])
                    self.assertLess(
                        evaluation["candidate_nll"], evaluation["parent_nll"]
                    )
                    current = load_model(root, name, "candidate", "fresh:one")
                    self.assertEqual(
                        resumed["receipts"][name]["bundle_digest"],
                        current.bundle.digest(),
                    )
                    training = json.loads((root / f"{name}-training.json").read_text())
                    self.assertEqual(
                        current.bundle.training_lineage["dataset"],
                        training["producer_dataset_sha256"],
                    )
                    self.assertTrue(training["source_unchanged"])
                    for row in training["rows"]:
                        expected_consumed.add((row["partition"], row["request_id"]))
                        original = db.execute(
                            "SELECT payload,receipt FROM intents WHERE partition=? AND request=?",
                            (row["partition"], row["request_id"]),
                        ).fetchone()
                        self.assertEqual(
                            (
                                row["payload"],
                                row["payload_sha256"],
                                row["receipt_sha256"],
                            ),
                            (
                                json.loads(original[0]),
                                digest(json.loads(original[0])),
                                digest(json.loads(original[1])),
                            ),
                        )
                    if name == "pred":
                        self.assertEqual(
                            current.kernel.optimizer_sha256,
                            training["training_receipt"]["candidate_optimizer_sha256"],
                        )
                self.assertEqual(
                    set(
                        db.execute("SELECT partition,request FROM population_consumed")
                    ),
                    expected_consumed,
                )
            owner = CellOwner(root / "owner.sqlite")
            try:
                for run_id, request in (
                    ("fresh:one", "different:request"),
                    ("different:run", "fresh"),
                ):
                    with self.subTest(run=run_id, request=request):
                        act = components(root, run_id, "candidate")["act"]
                        target = partition("act", run_id)
                        if run_id != "fresh:one":
                            owner.create(
                                target, act, budget=BUDGET, total_work_units=TOTAL
                            )
                        arguments = {
                            "action": 1,
                            "verify_partition": partition("verify", "fresh:one").digest,
                            "verify_request": "fresh",
                        }
                        with self.assertRaises(PendingExecution) as caught:
                            owner.step(target, act, request, arguments)
                        self.assertIsInstance(caught.exception.__cause__, CellError)
                        self.assertEqual(
                            str(caught.exception.__cause__),
                            "verification is bound to another action operation",
                        )
                with sqlite3.connect(root / "tools.sqlite") as tools:
                    self.assertEqual(
                        tools.execute("SELECT count(*) FROM operations").fetchone()[0],
                        3,
                    )
            finally:
                owner.close()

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
