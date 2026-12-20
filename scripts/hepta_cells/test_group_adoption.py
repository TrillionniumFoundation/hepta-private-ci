"""Real SQLite owner regressions; fixture approvals do not claim task benefit."""

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from .bundle import Bundle, OPTIONAL, REQUIRED
from .component_types import (
    CellError,
    GroupQualification,
    OwnerLimits,
    PendingExecution,
    Qualification,
    digest,
)
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .population import CellSpec, LINEAGES, PopulationPlan
from .population_closure import BUDGET, TOTAL, PROFILE, partition, semantic
from .temporal import TemporalConfig, TemporalKernel
from .temporal_component import TemporalComponent


TABLES = (
    "cells",
    "intents",
    "attempts",
    "history",
    "checkpoints",
    "population_current",
    "population_partitions",
    "population_consumed",
    "group_adoptions",
)


def snapshot(owner):
    return {
        name: [
            list(row)
            for row in owner.db.execute(f"SELECT * FROM {name} ORDER BY rowid")
        ]
        for name in TABLES
    }


def fixture(root, *, observe_pred=True, limits=None):
    sources = {name.lower(): NumericAlgorithm("dot", digest(name)) for name in LINEAGES}
    sources["mem"] = semantic("mem", np.zeros((2, 2)), np.zeros(2))
    mem, _ = sources["mem"].propose(
        [np.array([1.0, 0.0])],
        np.array([1]),
        artifact_id="artifact:mem:group",
        evaluation_profile=PROFILE,
    )
    kernel = TemporalKernel("pred", TemporalConfig(2, 1, 2, hidden_dim=2, seed=7))
    fields = {name: digest(["group-test", name]) for name in REQUIRED}
    fields.update({name: None for name in OPTIONAL})
    fields.update(
        base=kernel.kernel_sha256,
        heads=kernel.heads_sha256,
        composition=kernel.config.sha256,
    )
    sources["pred"] = TemporalComponent(
        kernel, Bundle("artifact:pred:source", 1, fields), "train:0"
    )
    trained, cost = kernel.train_candidate(
        np.array([[[1.0, 0.0], [0.0, 1.0]]]),
        np.zeros((1, 1)),
        np.array([[False, True]]),
    )
    bundle = sources["pred"].bundle.successor(
        "artifact:pred:group",
        dict(fields, base=trained.kernel_sha256, heads=trained.heads_sha256),
        cost["data_sha256"],
        digest("group-test-adam"),
        PROFILE,
    )
    candidates = {"mem": mem, "pred": TemporalComponent(trained, bundle, "train:0")}
    specs = []
    for lineage in LINEAGES:
        name = lineage.lower()
        family, kind, scope = (
            ("shared_semantic", "shared_head", "heads")
            if name == "mem"
            else ("stateful_temporal", "gru", "kernel_and_heads")
            if name == "pred"
            else ("deterministic", "numerical", "frozen")
        )
        specs.append(
            CellSpec(
                name,
                lineage,
                family,
                kind,
                sources[name].identity.digest,
                "objective:" + name,
                trainable=scope,
                update_rule=candidates[name].bundle.training_lineage["update_rule"]
                if name in candidates
                else None,
                evaluation_profile=PROFILE if name in candidates else None,
                min_observations=1,
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        )
    plan = PopulationPlan("principal:closure", "agent:closure", tuple(specs))
    owner = CellOwner(root / "owner.sqlite", population=plan, limits=limits)
    for name, component in sources.items():
        owner.create(partition(name), component, budget=BUDGET, total_work_units=TOTAL)
    owner.step(partition("mem"), sources["mem"], "observe:0", {"inputs": [[1.0, 0.0]]})
    if observe_pred:
        for cursor, value in enumerate(([1.0, 0.0], [0.0, 1.0])):
            owner.step(
                partition("pred"),
                sources["pred"],
                "observe:" + str(cursor),
                {"operation": "observe", "observation": value, "cursor": cursor},
            )
    return owner, sources, candidates


def request(owner, sources, candidates):
    members = tuple((partition(name), candidates[name]) for name in ("mem", "pred"))
    qualified = GroupQualification(
        owner.population_snapshot()["digest"],
        tuple(
            sorted(
                (
                    part.digest,
                    sources[part.cell_id].identity.digest,
                    component.identity.digest,
                )
                for part, component in members
            )
        ),
        digest("test-only joint qualification; no efficacy claim"),
    )
    return members, qualified


def crash_before_commit(root):
    root = Path(root)
    owner, sources, candidates = fixture(root)
    (root / "before.json").write_text(json.dumps(snapshot(owner)))
    members, qualified = request(owner, sources, candidates)
    owner.qualify_group = lambda value: value == qualified
    candidates["pred"].initial_state = lambda: os._exit(73)
    owner.adopt_group(members, qualified)


class GroupAdoptionTests(unittest.TestCase):
    def test_atomic_commit_retains_budgets_and_exact_replay_after_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, sources, candidates = fixture(root)
            members, qualified = request(owner, sources, candidates)
            remaining = {
                name: owner.status(partition(name))["remaining_work_units"]
                for name in candidates
            }
            owner.qualify_group = lambda value: value == qualified
            receipt = owner.adopt_group(members, qualified)
            for name in candidates:
                state = owner.status(partition(name))
                self.assertEqual(
                    state["identity"],
                    receipt["checkpoints"][partition(name).digest]["identity"],
                )
                self.assertEqual(state["epoch"], 1)
                self.assertEqual(state["remaining_work_units"], remaining[name])
            self.assertEqual(
                owner.db.execute("SELECT count(*) FROM population_consumed").fetchone()[
                    0
                ],
                3,
            )
            committed = snapshot(owner)
            owner.close()
            owner = CellOwner(root / "owner.sqlite")
            try:
                owner.qualify_group = lambda _: self.fail(
                    "historical replay called evaluator"
                )
                self.assertEqual(owner.adopt_group(members, qualified), receipt)
                self.assertEqual(snapshot(owner), committed)
                json.dumps(receipt, allow_nan=False)
            finally:
                owner.close()

    def test_individual_approvals_do_not_qualify_a_group_and_single_api_remains(self):
        with tempfile.TemporaryDirectory() as directory:
            owner, sources, candidates = fixture(Path(directory))
            try:
                members, qualified = request(owner, sources, candidates)
                before = snapshot(owner)
                owner.qualify = lambda _: True
                for callback in (None, lambda _: False):
                    owner.qualify_group = callback
                    with self.assertRaisesRegex(CellError, "combination"):
                        owner.adopt_group(members, qualified)
                    self.assertEqual(snapshot(owner), before)
                owner.adopt(
                    partition("mem"),
                    candidates["mem"],
                    Qualification(
                        sources["mem"].identity.digest,
                        candidates["mem"].identity.digest,
                        digest("single test"),
                    ),
                )
                self.assertEqual(owner.status(partition("mem"))["epoch"], 1)
                self.assertEqual(owner.status(partition("pred"))["epoch"], 0)
            finally:
                owner.close()

    def test_second_member_failures_leave_every_retained_table_unchanged(self):
        for mode in ("observations", "pending", "capacity", "scope", "initial_state"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                limits = (
                    replace(OwnerLimits(), max_epochs=8) if mode == "capacity" else None
                )
                owner, sources, candidates = fixture(
                    Path(directory), observe_pred=mode != "observations", limits=limits
                )
                try:
                    if mode == "pending":
                        with self.assertRaises(PendingExecution):
                            owner.step(
                                partition("pred"),
                                sources["pred"],
                                "invalid-cursor",
                                {
                                    "operation": "observe",
                                    "observation": [1.0, 0.0],
                                    "cursor": 99,
                                },
                            )
                    if mode == "scope":
                        candidates["pred"]._bundle.training_lineage["update_rule"] = (
                            digest("different rule")
                        )
                    members, qualified = request(owner, sources, candidates)
                    owner.qualify_group = lambda value: value == qualified
                    if mode == "initial_state":

                        def interrupted():
                            raise KeyboardInterrupt("second initialization interrupted")

                        candidates["pred"].initial_state = interrupted
                    before = snapshot(owner)
                    with self.assertRaises(
                        KeyboardInterrupt if mode == "initial_state" else CellError
                    ):
                        owner.adopt_group(members, qualified)
                    self.assertFalse(owner.db.in_transaction)
                    self.assertEqual(snapshot(owner), before)
                    owner.close()
                    owner = CellOwner(Path(directory) / "owner.sqlite")
                    self.assertEqual(snapshot(owner), before)
                finally:
                    owner.close()

    def test_group_rejects_duplicate_logical_cell_and_unbound_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            owner, sources, candidates = fixture(Path(directory))
            try:
                members, qualified = request(owner, sources, candidates)
                owner.qualify_group = lambda _: True
                before = snapshot(owner)
                other = partition("mem", "other-run")
                duplicate = GroupQualification(
                    qualified.source_population_digest,
                    tuple(
                        sorted(
                            (
                                qualified.members[0]
                                if qualified.members[0][0] == partition("mem").digest
                                else qualified.members[1],
                                (
                                    other.digest,
                                    sources["mem"].identity.digest,
                                    candidates["mem"].identity.digest,
                                ),
                            )
                        )
                    ),
                    qualified.evaluation_digest,
                )
                with self.assertRaisesRegex(CellError, "combination"):
                    owner.adopt_group(
                        (
                            (partition("mem"), candidates["mem"]),
                            (other, candidates["mem"]),
                        ),
                        duplicate,
                    )
                with self.assertRaisesRegex(CellError, "combination"):
                    owner.adopt_group(
                        ((partition("mem"), sources["mem"]), members[1]), qualified
                    )
                self.assertEqual(snapshot(owner), before)
            finally:
                owner.close()

    def test_callback_cannot_admit_stale_population_epoch_or_mutate_qualification(self):
        for mode in ("epoch", "qualification", "candidate"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                owner, sources, candidates = fixture(Path(directory))
                try:
                    members, qualified = request(owner, sources, candidates)
                    before = [snapshot(owner)]

                    def evaluate(value):
                        if mode == "epoch":
                            owner.rollback(
                                partition("mem"),
                                sources["mem"],
                                sources["mem"].identity.digest,
                            )
                            before[0] = snapshot(owner)
                        elif mode == "qualification":
                            object.__setattr__(
                                value,
                                "evaluation_digest",
                                digest("unrelated evaluation"),
                            )
                        else:
                            candidates["pred"]._bundle.training_lineage[
                                "update_rule"
                            ] = digest("new rule")
                        return True

                    owner.qualify_group = evaluate
                    with self.assertRaises(CellError):
                        owner.adopt_group(members, qualified)
                    self.assertEqual(snapshot(owner), before[0])
                finally:
                    owner.close()

    def test_process_exit_before_second_state_write_leaves_no_partial_adoption(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    "from hepta_cells.test_group_adoption import crash_before_commit; "
                    "import sys,numpy; assert numpy.__version__ == sys.argv[2]; "
                    "crash_before_commit(sys.argv[1])",
                    directory,
                    np.__version__,
                ],
                env=dict(
                    os.environ,
                    PYTHONPATH=os.pathsep.join(
                        filter(
                            None,
                            (
                                str(Path(__file__).resolve().parents[1]),
                                os.environ.get("PYTHONPATH", ""),
                            ),
                        )
                    ),
                ),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 73, result.stderr)
            owner = CellOwner(Path(directory) / "owner.sqlite")
            try:
                self.assertEqual(
                    snapshot(owner),
                    json.loads((Path(directory) / "before.json").read_text()),
                )
            finally:
                owner.close()


if __name__ == "__main__":
    unittest.main()
