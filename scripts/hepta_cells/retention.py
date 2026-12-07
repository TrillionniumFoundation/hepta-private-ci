"""Bounded retention proposals over the existing trainable PlasticBank.

Splitting clones one shared factor and preserves every function before fitting.
The explicit task route is observed input, not inferred from private labels.
All returned candidates are research objects; no daemon adoption is performed.
"""

import copy
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np

from .plastic_bank import PlasticBank
from .semantic import LocalHead, LocalObjective, _digest, _frozen


class UnknownTask(ValueError):
    """A visible context has no admitted head; callers must not guess a route."""


class RetentionBank:
    """A bounded partition of task heads with canonical factor ownership."""

    def __init__(self, width, rank, tasks, seed, layout="shared"):
        if layout not in ("shared", "experts"):
            raise ValueError("unknown initial factor ownership")
        tasks = tuple(tasks)
        if not 1 <= len(tasks) <= 32 or len(set(tasks)) != len(tasks):
            raise ValueError("bounded distinct task roster required")
        groups = (tuple(tasks),) if layout == "shared" else tuple((t,) for t in tasks)
        self.groups = [
            PlasticBank("shared_plastic", width, rank, g, seed) for g in groups
        ]
        self.tasks = tuple(tasks)
        for group in self.groups:
            group.objective = LocalObjective("mse", 1, "declared-numeric-function")

    def _group(self, task):
        matches = [i for i, g in enumerate(self.groups) if task in g.config["task_ids"]]
        if len(matches) != 1:
            raise UnknownTask("task must have one canonical owner")
        return matches[0]

    def head(self, task):
        return self.groups[self._group(task)].head(task)

    def register_task(self, task, *, owner_task, layout="shared"):
        """Propose an observed new context; preserve every old function exactly.

        The host must admit the context and its sources separately. No outcome,
        evaluator task label, authority or model benefit is inferred here.
        """
        if (
            task in self.tasks
            or len(self.tasks) >= 32
            or layout not in ("shared", "separate")
        ):
            raise ValueError("new bounded context and explicit ownership required")
        index = self._group(owner_task)
        source = self.groups[index]
        new = PlasticBank(
            "shared_plastic",
            source.config["width"],
            source.config["rank"],
            (task,),
            source.config["seed"],
        )
        new.objective = source.objective
        candidate = copy.copy(self)
        candidate.tasks = self.tasks + (task,)
        candidate.groups = self.groups.copy()
        if layout == "separate":
            candidate.groups.append(new)
        else:
            joined = copy.deepcopy(source)
            joined.config["task_ids"].append(task)
            for name in ("second", "bias", "steps"):
                setattr(
                    joined,
                    name,
                    np.concatenate((getattr(source, name), getattr(new, name))),
                )
            candidate.groups[index] = joined
        return candidate

    @property
    def digest(self):
        return _digest(
            "hepta.retention-bank.v1", self.tasks, *(g.digest for g in self.groups)
        )

    @property
    def parameters(self):
        return sum(g.resources()["total_parameters"] for g in self.groups)

    def split(self, task):
        """Isolate a task by copying parameters, without using any outcomes."""
        index = self._group(task)
        group = self.groups[index]
        roster = group.config["task_ids"]
        if len(roster) == 1:
            return None
        candidate = copy.copy(self)
        candidate.groups = self.groups.copy()
        pieces = []
        for tasks in ([t for t in roster if t != task], [task]):
            piece = copy.deepcopy(group)
            indices = [roster.index(t) for t in tasks]
            piece.config["task_ids"] = tasks
            for name in ("second", "bias", "steps"):
                setattr(piece, name, getattr(group, name)[indices].copy())
            pieces.append(piece)
        candidate.groups[index : index + 1] = pieces
        return candidate

    def step(self, task, features, targets, rate):
        index = self._group(task)
        fitted, receipt = self.groups[index].propose(
            task, features, targets, updates=1, learning_rate=rate
        )
        candidate = copy.copy(self)
        candidate.groups = self.groups.copy()
        candidate.groups[index] = fitted
        return candidate, receipt

    def private_function_step(self, task, features, targets, rate):
        """Update an isolated rank-1 function directly, then lift to U=w, v=1.

        A shared factor is never rewritten by this operation. The extra
        materialization multiply and the committed ndarray payload are reported.
        """
        index = self._group(task)
        group, head = self.groups[index], self.head(task)
        if group.config["task_ids"] != [task] or group.config["rank"] != 1:
            raise ValueError("function-space lift requires an isolated rank-1 owner")
        if type(rate) not in (int, float) or not np.isfinite(rate) or rate <= 0:
            raise ValueError("positive finite learning rate required")
        x = _frozen(features)
        if x.ndim != 2 or x.shape[1] != head.first.shape[0] or not 1 <= len(x) <= 4096:
            raise ValueError("finite bounded feature batch required")
        y = group.objective.targets(targets, len(x))
        if group.steps[0] == np.iinfo(np.int64).max:
            raise ValueError("training step limit reached")
        linear = LocalHead(head.first @ head.second, head.bias)
        loss, gradient = group.objective.loss_and_gradient(linear.predict(x), y)
        fitted = linear.gradient_step(x, gradient, rate)
        updated = copy.copy(group)
        updated.first = fitted.first[None]
        updated.second = np.ones((1, 1, 1), dtype=np.float64)
        updated.bias = fitted.bias[None]
        updated.steps = group.steps + 1
        candidate = copy.copy(self)
        candidate.groups = self.groups.copy()
        candidate.groups[index] = updated
        width = head.first.size
        return candidate, dict(
            forward_mac=int(len(x) * width),
            gradient_mac=int(len(x) * width + width),
            materialization_mac=int(width),
            losses=[loss],
            geometry="function_space_private",
            parameter_payload_written_bytes=sum(
                a.nbytes for a in (updated.first, updated.second, updated.bias)
            ),
            optimizer_payload_written_bytes=updated.steps.nbytes,
            write_scope="new committed ndarray payload; excludes immutable head copies, temporaries, allocator, hashing and IO",
        )

    def readout_step(self, task, features, targets, rate):
        """Fit only this readout/bias; retain the shared basis and all old heads."""
        owner = self._group(task)
        group, head = self.groups[owner], self.head(task)
        index = group.config["task_ids"].index(task)
        if type(rate) not in (int, float) or not np.isfinite(rate) or rate <= 0:
            raise ValueError("positive finite learning rate required")
        x = _frozen(features)
        if x.ndim != 2 or x.shape[1] != head.first.shape[0] or not 1 <= len(x) <= 4096:
            raise ValueError("finite bounded feature batch required")
        if (
            group.config["arm"] == "frozen"
            or group.steps[index] == np.iinfo(np.int64).max
        ):
            raise ValueError("frozen or exhausted readout cannot train")
        y = group.objective.targets(targets, len(x))
        projected = x @ head.first
        loss, gradient = group.objective.loss_and_gradient(
            projected @ head.second + head.bias, y
        )
        updated = copy.copy(group)
        updated.second, updated.bias, updated.steps = (
            group.second.copy(),
            group.bias.copy(),
            group.steps.copy(),
        )
        updated.second[index] = head.second - rate * (projected.T @ gradient)
        updated.bias[index] = head.bias - rate * gradient.sum(axis=0)
        updated.steps[index] += 1
        if not np.isfinite(updated.second).all() or not np.isfinite(updated.bias).all():
            raise FloatingPointError("nonfinite readout candidate")
        candidate = copy.copy(self)
        candidate.groups = self.groups.copy()
        candidate.groups[owner] = updated
        return candidate, dict(
            forward_mac=int(len(x) * (head.first.size + head.second.size)),
            gradient_mac=int(len(x) * head.second.size),
            losses=[loss],
            geometry="frozen_readout",
            update_scope="current readout/bias only; existing first factor and old heads retained",
            parameter_payload_written_bytes=updated.second.nbytes + updated.bias.nbytes,
            optimizer_payload_written_bytes=updated.steps.nbytes,
        )

    def checkpoint(self, directory, *, cursor, plan_sha256):
        root = Path(directory)
        root.mkdir(exist_ok=False)
        parts = []
        for index, group in enumerate(self.groups):
            name = f"group-{index}.npz"
            digest = group.checkpoint(
                root / name, cursor=cursor, plan_sha256=plan_sha256
            )
            parts.append(dict(name=name, sha256=digest))
        statement = dict(
            schema="hepta.retention-checkpoint.v1",
            tasks=self.tasks,
            cursor=cursor,
            plan_sha256=plan_sha256,
            bank_digest=self.digest,
            parts=parts,
        )
        raw = json.dumps(statement, sort_keys=True, allow_nan=False).encode()
        with (root / "manifest.json").open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def restore(cls, directory, *, manifest_sha256, plan_sha256):
        root = Path(directory)
        raw = (root / "manifest.json").read_bytes()
        if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != manifest_sha256:
            raise ValueError("checkpoint manifest differs")
        manifest = json.loads(raw)
        if (
            manifest.get("schema") != "hepta.retention-checkpoint.v1"
            or (manifest.get("plan_sha256") != plan_sha256)
            or not 1 <= len(manifest["parts"]) <= 32
        ):
            raise ValueError("checkpoint schema, plan or group bound differs")
        bank = cls.__new__(cls)
        bank.tasks, bank.groups = tuple(manifest["tasks"]), []
        for index, part in enumerate(manifest["parts"]):
            if part["name"] != f"group-{index}.npz":
                raise ValueError("checkpoint part name differs")
            group, cursor = PlasticBank.restore(
                root / part["name"],
                expected_sha256=part["sha256"],
                plan_sha256=plan_sha256,
            )
            if cursor != manifest["cursor"]:
                raise ValueError("group curriculum cursors differ")
            group.objective = LocalObjective("mse", 1, "declared-numeric-function")
            bank.groups.append(group)
        for task in bank.tasks:
            bank._group(task)
        if sorted(t for g in bank.groups for t in g.config["task_ids"]) != sorted(
            bank.tasks
        ):
            raise ValueError("restored task roster differs")
        if bank.digest != manifest["bank_digest"]:
            raise ValueError("restored function ownership differs")
        return bank, manifest["cursor"]


class MacBudget:
    """An analytic dense-MAC cap, not a CPU-time, energy or money meter."""

    def __init__(self, limit):
        if type(limit) is not int or not 0 <= limit <= 10**10:
            raise ValueError("bounded nonnegative integer MAC limit required")
        self.limit, self.used = limit, 0
        self.counts = {"training": 0, "validation": 0}

    def charge(self, kind, amount):
        if kind not in self.counts or type(amount) is not int or amount < 0:
            raise ValueError("invalid arithmetic charge")
        if amount > self.limit - self.used:
            raise ValueError("arithmetic budget exhausted")
        self.used += amount
        self.counts[kind] += amount


def training_mac(bank, task, rows, *, geometry="factor"):
    head = bank.head(task)
    if geometry == "frozen_readout":
        if head.second is None:
            raise ValueError("factored head required for frozen-basis readout")
        return int(rows * (head.first.size + 2 * head.second.size))
    if geometry == "function_space_private":
        if head.second is None or head.first.shape[1] != 1:
            raise ValueError("private rank-1 function-space update required")
        return int((2 * rows + 1) * head.first.size)
    if geometry != "factor":
        raise ValueError("unknown update geometry")
    if head.second is None:
        return int(rows * 2 * head.first.size)
    return int(rows * (3 * head.first.size + 3 * head.second.size))


def fit_budget(
    bank, panels, schedule, budget, *, rate=0.05, max_steps=2048, geometry="factor"
):
    """Train a candidate on admitted training panels; charge failed attempts too."""
    if not schedule or any(t not in panels for t in schedule):
        raise ValueError("training schedule must name admitted panels")
    if type(max_steps) is not int or not 0 <= max_steps <= 8192:
        raise ValueError("bounded update count required")
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    current, steps, losses = bank, 0, []
    payload_bytes = (
        dict(parameters=0, optimizer=0)
        if geometry in ("function_space_private", "frozen_readout")
        else None
    )
    before = budget.used
    for step in range(max_steps):
        task = schedule[step % len(schedule)]
        x, y = panels[task]
        cost = training_mac(current, task, len(x), geometry=geometry)
        if cost > budget.limit - budget.used:
            break
        budget.charge("training", cost)
        method = {
            "factor": "step",
            "function_space_private": "private_function_step",
            "frozen_readout": "readout_step",
        }[geometry]
        step_function = getattr(current, method)
        current, receipt = step_function(task, x, y, rate)
        if receipt["forward_mac"] + receipt["gradient_mac"] != cost:
            raise RuntimeError(
                "source training receipt differs from charged arithmetic"
            )
        if payload_bytes is not None:
            payload_bytes["parameters"] += receipt["parameter_payload_written_bytes"]
            payload_bytes["optimizer"] += receipt["optimizer_payload_written_bytes"]
        steps += 1
        losses.append(receipt["losses"][0])
    return current, dict(
        steps=steps,
        dense_mac=budget.used - before,
        losses=losses,
        geometry=geometry,
        committed_ndarray_payload_bytes=payload_bytes,
        wall_ns=time.perf_counter_ns() - wall,
        process_cpu_ns=time.process_time_ns() - cpu,
    )


def validation_losses(bank, panels, budget):
    result = {}
    for task, (features, targets) in panels.items():
        head = bank.head(task)
        cost = int(
            len(features)
            * (head.first.size + (0 if head.second is None else head.second.size))
        )
        budget.charge("validation", cost)
        result[task] = float(np.mean((head.predict(features) - targets) ** 2))
    return result


def choose_candidate(
    parent,
    candidates,
    validation,
    budget,
    *,
    current_task,
    retention_tolerance=0.005,
    parameter_price=0.0001,
):
    """Select using development data only; every attempted candidate remains charged.

    The price has declared MSE/parameter units; it is not measured monetary cost.
    Old tasks have a separate per-task noninferiority constraint.
    """
    values = (retention_tolerance, parameter_price)
    if any(type(v) not in (int, float) or not np.isfinite(v) or v < 0 for v in values):
        raise ValueError("finite nonnegative gate parameters required")
    if current_task not in validation or not 1 <= len(candidates) <= 8:
        raise ValueError("bounded candidates and current task validation required")
    baseline = validation_losses(parent, validation, budget)
    base_score = float(np.mean(list(baseline.values())))
    chosen, best, decisions = parent, base_score, []
    for name, candidate in candidates:
        losses = validation_losses(candidate, validation, budget)
        retained = all(
            losses[t] <= baseline[t] + retention_tolerance
            for t in validation
            if t != current_task
        )
        extra = candidate.parameters - parent.parameters
        score = float(np.mean(list(losses.values()))) + parameter_price * max(extra, 0)
        admissible = retained and np.isfinite(score)
        decisions.append(
            dict(
                name=name,
                losses=losses,
                retained=retained,
                parameter_delta=extra,
                score=score,
                improves_incumbent=admissible and score < base_score,
            )
        )
        if admissible and score < best:
            chosen, best = candidate, score
    return chosen, dict(
        baseline=baseline,
        baseline_score=base_score,
        selected_digest=chosen.digest,
        candidates=decisions,
    )
