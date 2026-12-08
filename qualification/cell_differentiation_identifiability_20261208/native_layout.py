"""Exercise pinned Hepta semantic producers with two parameter storage layouts.

This module changes neither Hepta algorithms nor its seven-role admission policy.
A synthetic task index is not a biological functional lineage.
"""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np

VENDOR = Path(__file__).resolve().parent / "vendor"
sys.path.insert(0, str(VENDOR))

from hepta_cells.component_types import Budget, Partition, digest
from hepta_cells.deterministic import NumericAlgorithm
from hepta_cells.lifecycle import CellOwner
from hepta_cells.population import CellSpec, LINEAGES, PopulationPlan
from hepta_cells.semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SharedSemanticPool,
)
from hepta_cells.semantic_component import SemanticComponent, semantic_bundle


def array_digest(array):
    array = np.asarray(array)
    return hashlib.sha256(
        str((array.dtype.str, array.shape)).encode() + array.tobytes()
    ).hexdigest()


def panel(width=4):
    return np.array(
        [[1.0 if (i >> bit) & 1 else -1.0 for bit in range(width)]
         for i in range(2**width)],
        dtype=np.float64,
    )


def targets(features, task, outputs=2):
    slopes = np.arange(-3, 4, dtype=np.float64)
    first = features @ np.array([slopes[task], 0.5, -0.25, 0.125])
    if outputs == 1:
        return first[:, None]
    second = features @ np.array([0.25, slopes[6-task], -0.125, 0.5])
    return np.stack([first, second], axis=1)


def event_stream(seed, epochs, tasks=7, batch_rows=8):
    rng = np.random.default_rng(seed)
    task_ids, rows = [], []
    for _ in range(epochs):
        for task in rng.permutation(tasks):
            task_ids.append(int(task))
            rows.append(rng.integers(0, 16, batch_rows))
    return np.array(task_ids), np.array(rows), rng.bit_generator.state


class SemanticLayout:
    """Private objects or selected factor blocks; same native update operator."""

    def __init__(self, kind, initial):
        if kind not in ("private", "bank"):
            raise ValueError("unknown layout")
        self.kind = kind
        self.tasks = len(initial)
        self.rank = None if initial[0].second is None else initial[0].second.shape[0]
        self.first_shape = initial[0].first.shape
        self.output_dim = len(initial[0].bias)
        if kind == "private":
            self.private = [
                LocalHead(head.first, head.bias, head.second) for head in initial
            ]
        else:
            # Leading task axis is a block index. No shared trainable first factor.
            self.blocks = tuple(
                np.stack([head.arrays[index] for head in initial])
                for index in range(len(initial[0].arrays))
            )
        pin = digest("synthetic-identity-features-layout-study-v1")
        self.binding = SemanticBinding(*(pin for _ in range(5)))
        self.provider_calls = 0
        self.provider_rows = 0
        self.proposal_calls = 0
        self.layout_write_scalars = 0
        self.pool = SharedSemanticPool()

        def encode(inputs):
            values = np.asarray(inputs, dtype=np.float64)
            if values.shape != (len(inputs), self.first_shape[0]):
                raise ValueError("invalid synthetic feature shape")
            self.provider_calls += 1
            self.provider_rows += len(values)
            return values

        self.pool.register_backend(
            CallableFeatureBackend(
                self.binding, self.first_shape[0], encode, lambda: pin
            )
        )
        self.bundles = [
            semantic_bundle(self.cell(task), f"study:initial:{task}")
            for task in range(self.tasks)
        ]

    def head(self, task):
        if not 0 <= task < self.tasks:
            raise ValueError("invalid task")
        if self.kind == "private":
            return self.private[task]
        first, bias, *second = (block[task] for block in self.blocks)
        return LocalHead(first, bias, second[0] if second else None)

    def cell(self, task):
        return SemanticCell(
            f"task:{task}", self.binding, self.head(task),
            LocalObjective("mse", self.output_dim, "synthetic-two-output-target"),
        )

    def component(self, task):
        return SemanticComponent(self.pool, self.cell(task), self.bundles[task])

    def update(self, task, inputs, labels, event, rate):
        component, candidate = self.component(task).propose(
            [row.copy() for row in inputs], labels,
            artifact_id=f"study:event:{event}:task:{task}",
            evaluation_profile=digest("fixed-layout-equivalence-only-v1"),
            steps=1, learning_rate=rate,
        )
        if candidate.training_receipt["status"] != "completed":
            raise AssertionError("native producer did not complete")
        if candidate.training_receipt["completed_steps"] != 1:
            raise AssertionError("native producer update count differs")
        if self.kind == "private":
            self.private[task] = candidate.head
        else:
            for block, value in zip(self.blocks, candidate.head.arrays, strict=True):
                block[task] = value
        self.bundles[task] = component.bundle
        self.proposal_calls += 1
        self.layout_write_scalars += sum(a.size for a in candidate.head.arrays)
        return candidate

    def parameters(self):
        return np.stack([
            np.concatenate([a.ravel() for a in self.head(task).arrays])
            for task in range(self.tasks)
        ])

    def predict_all(self, features):
        # Diagnostic only. Training executes one chosen block in both arms.
        return np.stack([self.head(task).predict(features) for task in range(self.tasks)])


def require_equal(left, right, where):
    left, right = np.asarray(left), np.asarray(right)
    if left.dtype != right.dtype or left.shape != right.shape or left.tobytes() != right.tobytes():
        difference = float(np.max(np.abs(left - right)))
        raise AssertionError(f"{where}: exact mismatch, max_abs={difference}")


def owner_probe(layout, directory):
    """Actual legal seven-role owner; final synthetic weights, no adoption claim."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    components, specs, payloads = {}, [], {}
    semantic_task = {"PERC": 0, "MEM": 1, "VERIFY": 2}
    budget = Budget(max_elapsed_ms=30_000)
    for lineage in LINEAGES:
        cell_id = lineage.lower()
        if lineage in semantic_task:
            head = layout.head(semantic_task[lineage])
            cell = SemanticCell(
                cell_id, layout.binding, head,
                LocalObjective("mse", layout.output_dim, "owner-layout-probe"),
            )
            component = SemanticComponent(
                layout.pool, cell, semantic_bundle(cell, f"owner:{cell_id}")
            )
            family, kernel = "shared_semantic", "shared_head"
            payloads[cell_id] = {"inputs": [[1.0, -1.0, 1.0, -1.0]]}
        else:
            component = NumericAlgorithm("dot", digest(f"numeric:{cell_id}"))
            family, kernel = "deterministic", "numerical"
            payloads[cell_id] = {"left": [2.0, 3.0], "right": [4.0, 5.0]}
        components[cell_id] = component
        specs.append(CellSpec(
            cell_id, lineage, family, kernel, component.identity.digest,
            f"objective:{cell_id}", budget=budget,
        ))
    plan = PopulationPlan("principal:layout", "agent:layout", tuple(specs))
    database = directory / "owner.sqlite"
    if database.exists():
        raise FileExistsError(database)
    receipts, states = {}, {}
    before_calls = layout.provider_calls
    owner = CellOwner(database, population=plan)
    try:
        for spec in plan.cells:
            partition = Partition(plan.principal_id, plan.agent_id, spec.cell_id, "run:one")
            component = components[spec.cell_id]
            owner.create(partition, component, budget=spec.budget,
                         total_work_units=spec.total_work_units)
            receipt = owner.step(partition, component, "request:one", payloads[spec.cell_id])
            if (receipt["status"], receipt["state_applied"], receipt["requires_recovery"]) != (
                "committed", True, False
            ):
                raise AssertionError("owner did not apply a successful step")
            state = json.loads(owner.db.execute(
                "SELECT state FROM cells WHERE partition=?", (partition.digest,)
            ).fetchone()["state"])
            if spec.lineage in semantic_task:
                expected = layout.head(semantic_task[spec.lineage]).predict(
                    np.array(payloads[spec.cell_id]["inputs"])
                ).tolist()
                if receipt["output"]["logits"] != expected:
                    raise AssertionError("owner did not execute actual native head")
                expected_state = dict(cell_id=spec.cell_id,
                    bundle_digest=component.identity.bundle_digest,
                    partition=partition.digest, steps=1, observations=1)
            else:
                if receipt["output"] != {"value": 23.0}:
                    raise AssertionError("deterministic owner result differs")
                expected_state = {"calls": 1}
            if state != expected_state or owner.status(partition)["sequence"] != 1:
                raise AssertionError("persisted owner state differs")
            receipts[spec.cell_id], states[spec.cell_id] = receipt, state
    finally:
        owner.close()
    after_first_calls = layout.provider_calls
    # New SQLite connection, exact retained policy/state. No fake readback callback.
    owner = CellOwner(database)
    try:
        if owner.population_plan != plan:
            raise AssertionError("cold owner lost retained population")
        for spec in plan.cells:
            partition = Partition(plan.principal_id, plan.agent_id, spec.cell_id, "run:one")
            repeated = owner.step(partition, components[spec.cell_id],
                                  "request:one", payloads[spec.cell_id])
            if repeated != receipts[spec.cell_id]:
                raise AssertionError("cold replay changed actual receipt")
            state = json.loads(owner.db.execute(
                "SELECT state FROM cells WHERE partition=?", (partition.digest,)
            ).fetchone()["state"])
            if state != states[spec.cell_id] or owner.status(partition)["sequence"] != 1:
                raise AssertionError("cold replay mutated persisted state")
    finally:
        owner.close()
    if after_first_calls - before_calls != 3 or layout.provider_calls != after_first_calls:
        raise AssertionError("owner replay re-executed or skipped the native provider")
    result = {
        "scope": "legal 3-semantic/4-deterministic frozen population; not seven trained lineages",
        "statuses": {key: value["status"] for key, value in receipts.items()},
        "all_state_applied": all(value["state_applied"] for value in receipts.values()),
        "first_provider_calls": 3, "cold_replay_provider_calls": 0,
        "states": states, "receipts": receipts,
        "checkpoint_scope": "SQLite close/reopen in the same process; not a new OS process",
    }
    (directory / "owner_receipts.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    return result


def run_native_case(plan, seed, rank, directory, *, event_limit=None, check_owner=False):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    cfg = plan["native_semantic"]
    initial = [
        LocalHead.initialize(plan["features"], cfg["outputs"], rank=rank,
                             seed=seed*100+task)
        for task in range(plan["tasks"])
    ]
    private, bank = SemanticLayout("private", initial), SemanticLayout("bank", initial)
    tasks, row_ids, rng_state = event_stream(
        seed, cfg["epochs"], plan["tasks"], plan["common_data"]["batch_rows"]
    )
    if event_limit is not None:
        tasks, row_ids = tasks[:event_limit], row_ids[:event_limit]
    features = panel(plan["features"])
    private_history, bank_history = [private.parameters()], [bank.parameters()]
    private_outputs, bank_outputs = [private.predict_all(features)], [bank.predict_all(features)]
    losses, receipts = [], []
    for index, (task, rows) in enumerate(zip(tasks, row_ids, strict=True)):
        task = int(task)
        inputs = features[rows]
        labels = targets(inputs, task, cfg["outputs"])
        before_private, before_bank = private.parameters(), bank.parameters()
        left = private.update(task, inputs, labels, index, cfg["learning_rate"])
        right = bank.update(task, inputs, labels, index, cfg["learning_rate"])
        require_equal(private.parameters(), bank.parameters(), f"native parameters event {index}")
        inactive = np.arange(plan["tasks"]) != task
        require_equal(private.parameters()[inactive], before_private[inactive], "private inactive")
        require_equal(bank.parameters()[inactive], before_bank[inactive], "bank inactive")
        if (left.loss_before, left.loss_after, left.dataset_digest) != (
            right.loss_before, right.loss_after, right.dataset_digest
        ):
            raise AssertionError("native loss/data trajectory differs")
        if [b.digest() for b in private.bundles] != [b.digest() for b in bank.bundles]:
            raise AssertionError("native source/candidate identity differs")
        left_prediction, right_prediction = private.predict_all(features), bank.predict_all(features)
        require_equal(left_prediction, right_prediction, f"native predictions event {index}")
        private_history.append(private.parameters())
        bank_history.append(bank.parameters())
        private_outputs.append(left_prediction)
        bank_outputs.append(right_prediction)
        losses.append([left.loss_before, left.loss_after, right.loss_before, right.loss_after])
        receipts.append({"event": index, "task": task,
                         "private": left.training_receipt, "bank": right.training_receipt})
    counter_names = ("provider_calls", "provider_rows", "proposal_calls", "layout_write_scalars")
    counters = {name: getattr(private, name) for name in counter_names}
    if counters != {name: getattr(bank, name) for name in counter_names}:
        raise AssertionError("native training work counts differ")
    if counters["proposal_calls"] != len(tasks) or counters["provider_calls"] != len(tasks):
        raise AssertionError("missing native update or dense provider execution")
    np.savez_compressed(
        directory / "trajectory.npz", tasks=tasks, row_ids=row_ids,
        private_parameters=np.array(private_history), bank_parameters=np.array(bank_history),
        private_predictions=np.array(private_outputs), bank_predictions=np.array(bank_outputs),
        losses=np.array(losses), feature_panel=features,
    )
    (directory / "training_receipts.jsonl").write_text(
        "".join(json.dumps(value, sort_keys=True) + "\n" for value in receipts)
    )
    expected = np.stack([targets(features, task, cfg["outputs"]) for task in range(plan["tasks"])])
    result = {
        "seed": seed, "rank": rank, "events": len(tasks), "bitwise_equivalent": True,
        "maximum_parameter_difference": 0.0, "maximum_prediction_difference": 0.0,
        "inactive_parameter_changes": 0,
        "parameters_per_block": private.parameters().shape[1],
        "total_parameter_scalars_per_arm": int(private.parameters().size),
        "active_parameter_scalars_per_training_event": private.parameters().shape[1],
        "training_counts_per_arm": counters,
        "training_forward_calls_per_arm": 3*len(tasks),
        "diagnostic_all_head_forward_calls_per_arm": (len(tasks)+1)*plan["tasks"],
        "first_panel_mse": float(np.mean((private_outputs[0]-expected)**2)),
        "last_panel_mse": float(np.mean((private_outputs[-1]-expected)**2)),
        "task_update_counts": np.bincount(tasks, minlength=plan["tasks"]).tolist(),
        "input_stream_sha256": array_digest(np.concatenate([tasks[:, None], row_ids], axis=1)),
        "generator_final_state": rng_state,
        "factor_mapping": "first/bias/second task blocks preserved; no gauge change or dense collapse",
        "model_scope": "real pinned Hepta SGD producer, synthetic frozen identity features",
    }
    if check_owner:
        result["owner"] = owner_probe(bank, directory / "owner")
    (directory / "summary.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result
