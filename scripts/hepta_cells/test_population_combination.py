"""Real SQLite and numerical-component integration for managed adoption."""

from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .bundle import Bundle, OPTIONAL, REQUIRED
from .component_types import (
    CellError,
    ComponentIdentity,
    Partition,
    PendingExecution,
    Qualification,
    RequestConflict,
    digest,
)
from .deterministic import NumericAlgorithm, ToolCell, ToolReply
from .lifecycle import CellOwner
from .population import CellSpec, LINEAGES, PopulationPlan
from .population_combination import GroupProposal, GroupQualification
from .semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SharedSemanticPool,
)
from .semantic_component import SemanticComponent, semantic_bundle
from .temporal import TemporalConfig, TemporalKernel
from .temporal_component import TemporalComponent


class LocalPort:
    def __init__(self):
        self.calls, self.fail = [], False

    def invoke(self, invocation):
        self.calls.append(invocation.operation_id)
        if self.fail:
            raise RuntimeError("retained pending operation")
        return ToolReply({"recorded": invocation.arguments}, 1)


class CombinationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "owner.sqlite"
        self.calls, self.port = [], LocalPort()
        binding = SemanticBinding(*(digest(name) for name in REQUIRED[:5]))
        pool = SharedSemanticPool()
        pool.register_backend(
            CallableFeatureBackend(
                binding,
                2,
                lambda rows: np.asarray(rows, dtype=np.float64),
                lambda: binding.base,
            )
        )
        cell = SemanticCell(
            "mem",
            binding,
            LocalHead(np.zeros((2, 2)), np.zeros(2)),
            LocalObjective("cross_entropy", 2, "fixture-class"),
        )
        mem = SemanticComponent(pool, cell, semantic_bundle(cell, "artifact:mem:0"))
        kernel = TemporalKernel("pred", TemporalConfig(2, 1, 2, 2))
        fields = {name: digest(name) for name in REQUIRED}
        fields.update({name: None for name in OPTIONAL})
        fields.update(
            base=kernel.kernel_sha256,
            heads=kernel.heads_sha256,
            composition=kernel.config.sha256,
        )
        pred = TemporalComponent(
            kernel, Bundle("artifact:pred:0", 1, fields), "bootstrap"
        )
        self.parents = {s.lower(): NumericAlgorithm("dot", digest(s)) for s in LINEAGES}
        self.parents.update(
            mem=mem,
            pred=pred,
            act=ToolCell(
                "record", digest("record-tool"), self.port, digest("record-bundle")
            ),
        )
        self.profile = digest("trusted-combination-test-profile")
        example, _ = mem.propose(
            [np.array([1.0, -0.5])],
            np.array([1]),
            artifact_id="artifact:example",
            evaluation_profile=self.profile,
            steps=2,
            learning_rate=0.1,
        )
        rules = {
            "mem": example.bundle.training_lineage["update_rule"],
            "pred": digest("adam-two-steps"),
        }
        specs = []
        for lineage in LINEAGES:
            name = lineage.lower()
            family, kind = (
                ("shared_semantic", "shared_head")
                if name == "mem"
                else ("stateful_temporal", "gru")
                if name == "pred"
                else ("deterministic", "tool_wrapper" if name == "act" else "numerical")
            )
            specs.append(
                CellSpec(
                    name,
                    lineage,
                    family,
                    kind,
                    self.parents[name].identity.digest,
                    "objective:" + name,
                    trainable="heads"
                    if name == "mem"
                    else "kernel_and_heads"
                    if name == "pred"
                    else "frozen",
                    update_rule=rules.get(name),
                    evaluation_profile=self.profile if name in rules else None,
                )
            )
        self.plan = PopulationPlan("principal:joint", "agent:joint", tuple(specs))
        self.owner = CellOwner(
            self.path, population=self.plan, qualify_group=self.qualify
        )
        self.addCleanup(lambda: self.owner.close())
        self.initial = dict(self.parents)
        self.create_run("bootstrap")
        self.observe("bootstrap")
        self.parent = self.owner.manage_composition(
            digest("declared-local-test-circuit")
        )

    def qualify(self, proposal, qualification):
        self.calls.append((proposal.digest, qualification.evaluation_digest))
        return qualification.proposal_digest == proposal.digest

    def partition(self, name, run="bootstrap"):
        return Partition(self.plan.principal_id, self.plan.agent_id, name, run)

    def component(self, name, run, components=None):
        value = (components or self.parents)[name]
        return (
            TemporalComponent(value.kernel, value.bundle, run)
            if name == "pred"
            else value
        )

    def create_run(self, run, names=None, owner=None, components=None):
        owner = owner or self.owner
        for name in names or self.parents:
            owner.create(
                self.partition(name, run), self.component(name, run, components)
            )

    def observe(self, run):
        self.owner.step(
            self.partition("mem", run),
            self.parents["mem"],
            "observe",
            {"inputs": [[1.0, -0.5]]},
        )
        for cursor, value in enumerate(([1.0, -0.5], [0.25, 0.5])):
            self.owner.step(
                self.partition("pred", run),
                self.component("pred", run),
                f"observe:{cursor}",
                {"operation": "observe", "cursor": cursor, "observation": value},
            )

    def prepare(self, operation="group:one", parent=None):
        # Fit actual retained source rows. Targets are a fixed trusted fixture,
        # not independently obtained environment feedback.
        snapshot = parent or self.owner.composition_snapshot()
        by_cell = {v["cell_id"]: v for v in snapshot["members"]}
        data = {}
        for name in ("mem", "pred"):
            rows = self.owner._population.observations(
                name, self.parents[name].identity, by_cell[name]["logical_epoch"]
            )
            data[name] = [
                (
                    part,
                    json.loads(
                        self.owner.db.execute(
                            "SELECT payload FROM intents WHERE partition=? AND request=?",
                            (part, request),
                        ).fetchone()[0]
                    ),
                )
                for part, request in rows
            ]
        features = [
            np.asarray(x) for _, payload in data["mem"] for x in payload["inputs"]
        ]
        mem, _ = self.parents["mem"].propose(
            features,
            np.ones(len(features), dtype=int),
            artifact_id="artifact:mem:" + operation,
            evaluation_profile=self.profile,
            steps=2,
            learning_rate=0.1,
        )
        episodes = {}
        for part, payload in data["pred"]:
            episodes.setdefault(part, []).append(
                (payload["cursor"], payload["observation"])
            )
        x = np.asarray(
            [[v for _, v in sorted(rows)] for _, rows in sorted(episodes.items())]
        )
        self.assertEqual(x.shape[1:], (2, 2))
        kernel, training = self.parents["pred"].kernel.train_candidate(
            x, np.zeros((len(x), 1)), np.tile([False, True], (len(x), 1)), updates=2
        )
        source = self.parents["pred"].bundle
        fields = dict(
            source.components, base=kernel.kernel_sha256, heads=kernel.heads_sha256
        )
        bundle = source.successor(
            "artifact:pred:" + operation,
            fields,
            training["data_sha256"],
            self.plan.spec(self.partition("pred")).update_rule,
            self.profile,
        )
        pred = TemporalComponent(kernel, bundle, "bootstrap")
        candidates = [(self.partition("mem"), mem), (self.partition("pred"), pred)]
        proposal = self.owner.prepare_group(operation, snapshot, candidates)
        return (
            proposal,
            candidates,
            GroupQualification(
                proposal.digest, digest(["evaluation", proposal.digest])
            ),
        )

    def adopt(self, prepared):
        result = self.owner.adopt_group(*prepared)
        self.parents.update({p.cell_id: c for p, c in prepared[1]})
        return result

    def tables(self):
        return {
            r[0]: [
                tuple(v)
                for v in self.owner.db.execute(
                    'SELECT * FROM "' + r[0] + '" ORDER BY rowid'
                )
            ]
            for r in self.owner.db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        }

    def test_real_training_atomic_commit_and_fresh_use(self):
        prepared = self.prepare()
        proposal, candidates, _ = prepared
        self.assertEqual(len(proposal.record()["parent"]["members"]), 7)
        self.assertEqual(GroupProposal.from_record(proposal.record()), proposal)
        self.assertEqual(
            GroupQualification.from_record(prepared[2].record()), prepared[2]
        )
        for partition, candidate in candidates:
            self.assertNotEqual(
                candidate.identity, self.parents[partition.cell_id].identity
            )
        result = self.adopt(prepared)
        self.assertEqual(
            result["committed_composition"], self.owner.composition_snapshot()
        )
        self.assertEqual(len(result["checkpoints"]), 2)
        expected_rows = {
            tuple(v)
            for target in proposal.record()["candidates"]
            for v in target["observations"]
        }
        self.assertEqual(
            {
                tuple(r)
                for r in self.owner.db.execute(
                    "SELECT partition,request FROM population_consumed"
                )
            },
            expected_rows,
        )
        self.create_run("new")
        self.observe("new")
        receipt = self.owner.step(
            self.partition("pred", "new"),
            self.component("pred", "new"),
            "predict",
            {"operation": "predict", "action": [0.0]},
        )
        self.assertEqual(
            receipt["composition"],
            dict(
                recorded_composition_digest=result["committed_composition"]["digest"],
                run_pin=result["committed_composition"]["digest"],
                pin_matched_at_record=True,
            ),
        )
        self.assertEqual(self.calls, [(proposal.digest, prepared[2].evaluation_digest)])

    def test_full_parent_missing_candidate_and_scope_rejections(self):
        prepared = self.prepare()
        before = self.tables()
        incomplete = self.parent.copy()
        incomplete["members"] = incomplete["members"][:-1]
        with self.assertRaisesRegex(CellError, "complete current vector"):
            self.owner.prepare_group("bad", incomplete, prepared[1])
        with self.assertRaisesRegex(CellError, "preparation"):
            self.owner.adopt_group(prepared[0], prepared[1][:1], prepared[2])
        foreign = replace(prepared[1][0][0], principal_id="principal:other")
        with self.assertRaisesRegex(CellError, "another population owner"):
            self.owner.prepare_group(
                "foreign", self.parent, [(foreign, prepared[1][0][1]), prepared[1][1]]
            )
        wrong = GroupQualification(
            digest("wrong-proposal"), prepared[2].evaluation_digest
        )
        with self.assertRaisesRegex(CellError, "another complete proposal"):
            self.owner.adopt_group(prepared[0], prepared[1], wrong)
        self.assertEqual(self.tables(), before)

    def test_create_and_settled_step_cannot_cross_cutover(self):
        self.create_run("partial", ["mem"])
        self.create_run("trajectory", ["mem", "pred", "act"])
        old_mem = self.owner.step(
            self.partition("mem", "trajectory"),
            self.parents["mem"],
            "old",
            {"inputs": [[1.0, -0.5]]},
        )
        old_act = self.owner.step(
            self.partition("act", "trajectory"),
            self.parents["act"],
            "old",
            {"value": 1},
        )
        prepared = self.prepare()
        old = dict(self.parents)
        self.adopt(prepared)
        with self.assertRaisesRegex(CellError, "pinned"):
            self.create_run("partial", ["pred"])
        for name, payload in (
            ("pred", {"operation": "predict", "action": [0.0]}),
            ("act", {"value": 2}),
        ):
            with self.assertRaisesRegex(CellError, "current composition"):
                self.owner.step(
                    self.partition(name, "trajectory"),
                    self.component(name, "trajectory", old),
                    "new",
                    payload,
                )
        self.assertEqual(
            self.owner.step(
                self.partition("mem", "trajectory"),
                old["mem"],
                "old",
                {"inputs": [[1.0, -0.5]]},
            ),
            old_mem,
        )
        self.assertEqual(
            self.owner.step(
                self.partition("act", "trajectory"), old["act"], "old", {"value": 1}
            ),
            old_act,
        )
        self.assertEqual(len(self.port.calls), 1)
        self.assertNotEqual(
            old_mem["composition"]["run_pin"],
            self.owner.composition_snapshot()["digest"],
        )

    def test_non_target_pending_blocks_entire_group(self):
        self.create_run("pending", ["act"])
        self.port.fail = True
        with self.assertRaises(PendingExecution):
            self.owner.step(
                self.partition("act", "pending"), self.parents["act"], "unknown", {}
            )
        prepared, before = self.prepare(), self.tables()
        with self.assertRaisesRegex(PendingExecution, "pending population"):
            self.owner.adopt_group(*prepared)
        self.assertEqual(self.tables(), before)

    def test_callback_observation_drift_rejected_across_connection(self):
        self.create_run("observer", ["mem"])
        prepared = self.prepare()
        peer = CellOwner(self.path)
        self.addCleanup(peer.close)

        def qualify(proposal, qualification):
            peer.step(
                self.partition("mem", "observer"),
                self.parents["mem"],
                "late",
                {"inputs": [[1.0, -0.5]]},
            )
            return True

        self.owner.qualify_group = qualify
        with self.assertRaisesRegex(CellError, "observation set changed"):
            self.owner.adopt_group(*prepared)
        self.assertEqual(self.owner.composition_snapshot(), self.parent)
        self.assertEqual(
            self.owner.db.execute(
                "SELECT count(*) FROM population_consumed"
            ).fetchone()[0],
            0,
        )

    def test_callback_parent_cas_and_immutable_records(self):
        prepared = self.prepare("main")
        alternate = self.prepare("peer")
        peer = CellOwner(self.path, qualify_group=lambda p, q: True)
        self.addCleanup(peer.close)

        def qualify(proposal, qualification):
            peer.adopt_group(*alternate)
            return True

        self.owner.qualify_group = qualify
        with self.assertRaisesRegex(CellError, "parent vector changed"):
            self.owner.adopt_group(*prepared)
        self.assertEqual(
            self.owner.db.execute(
                "SELECT count(*) FROM population_group_adoptions"
            ).fetchone()[0],
            1,
        )
        with self.assertRaises(RequestConflict):
            peer.adopt_group(
                alternate[0],
                alternate[1],
                GroupQualification(alternate[0].digest, digest("other-evaluation")),
            )

    def test_real_second_row_failure_rolls_back_every_table(self):
        prepared = self.prepare()
        self.owner.db.execute(
            "CREATE TEMP TRIGGER reject_second BEFORE UPDATE ON population_current WHEN NEW.cell_id='pred' BEGIN SELECT RAISE(ABORT,'second candidate failed'); END"
        )
        before = self.tables()
        with self.assertRaisesRegex(sqlite3.IntegrityError, "second candidate failed"):
            self.owner.adopt_group(*prepared)
        self.assertEqual(self.tables(), before)
        self.owner.db.execute("DROP TRIGGER reject_second")
        self.assertEqual(self.adopt(prepared)["status"], "committed")

    def test_ack_loss_cold_replay_and_later_composition(self):
        prepared = self.prepare()
        real = self.owner.db

        class LostAck:
            commits = 0

            def __getattr__(self, name):
                return getattr(real, name)

            def commit(self):
                real.commit()
                self.commits += 1
                if self.commits == 2:
                    raise OSError("commit acknowledgement lost")

        wrapped = LostAck()
        self.owner.db = self.owner._combination.db = wrapped
        with self.assertRaisesRegex(OSError, "acknowledgement lost"):
            self.owner.adopt_group(*prepared)
        self.owner.db = self.owner._combination.db = real
        self.parents.update({p.cell_id: c for p, c in prepared[1]})
        self.owner.close()
        self.owner = CellOwner(self.path, qualify_group=self.qualify)
        original = self.owner.adopt_group(*prepared)
        self.assertEqual(len(self.calls), 1)
        self.create_run("next")
        self.observe("next")
        second = self.prepare("group:two")
        self.adopt(second)
        before = self.tables()
        self.assertEqual(self.owner.adopt_group(*prepared), original)
        self.assertEqual(self.tables(), before)
        self.assertEqual(len(self.calls), 2)
        self.assertNotEqual(
            original["committed_composition"], self.owner.composition_snapshot()
        )

    def test_wal_reader_observes_whole_old_then_whole_new_vector(self):
        prepared = self.prepare()
        reader = sqlite3.connect(self.path, isolation_level=None)
        self.addCleanup(reader.close)
        reader.execute("BEGIN")
        before = reader.execute(
            "SELECT cell_id,identity,epoch FROM population_current ORDER BY cell_id"
        ).fetchall()
        self.adopt(prepared)
        self.assertEqual(
            reader.execute(
                "SELECT cell_id,identity,epoch FROM population_current ORDER BY cell_id"
            ).fetchall(),
            before,
        )
        reader.commit()
        after = reader.execute(
            "SELECT cell_id,identity,epoch FROM population_current ORDER BY cell_id"
        ).fetchall()
        self.assertEqual(
            [name for (name, _, old), (_, _, new) in zip(before, after) if old != new],
            ["mem", "pred"],
        )

    def test_managed_mode_blocks_single_cell_bypass(self):
        prepared = self.prepare()
        partition, component = prepared[1][0]
        current = self.parents["mem"]
        self.owner.qualify = lambda q: True
        for method, args in (
            (
                self.owner.adopt,
                (
                    partition,
                    component,
                    Qualification(
                        current.identity.digest,
                        component.identity.digest,
                        digest("single"),
                    ),
                ),
            ),
            (self.owner.rollback, (partition, current, current.identity.digest)),
            (self.owner.reset, (partition, current, current.identity.digest)),
            (
                self.owner.restore,
                (partition, current, digest("checkpoint"), current.identity.digest),
            ),
        ):
            with self.assertRaisesRegex(CellError, "group transition"):
                method(*args)

    def test_missing_managed_metadata_cannot_downgrade(self):
        self.owner.db.execute("DELETE FROM population_composition")
        with self.assertRaisesRegex(CellError, "metadata is missing"):
            self.owner.reset(
                self.partition("mem"),
                self.parents["mem"],
                self.parents["mem"].identity.digest,
            )
        for table in (
            "population_composition",
            "population_run_composition",
            "population_group_adoptions",
        ):
            self.owner.db.execute(f"DROP TABLE {table}")
        with self.assertRaisesRegex(CellError, "metadata is missing"):
            CellOwner(self.path)

    def test_actual_current_drift_rejects_snapshot_and_reopen(self):
        self.owner.db.execute(
            "UPDATE population_current SET epoch=epoch+1 WHERE cell_id='ctrl'"
        )
        with self.assertRaisesRegex(CellError, "actual current vector"):
            self.owner.composition_snapshot()
        with self.assertRaisesRegex(CellError, "actual current vector"):
            CellOwner(self.path)

    def test_callback_cannot_replace_frozen_proposal_bytes(self):
        prepared = self.prepare()
        before = self.tables()
        for subclass in (False, True):
            with self.subTest(subclass=subclass):

                def qualify(proposal, qualification):
                    record = proposal.record()
                    record["operation_id"] = "forged:operation"
                    body = GroupProposal.from_record(record).body

                    class Spoof(str):
                        def __eq__(self, other):
                            return True

                        def __ne__(self, other):
                            return False

                    object.__setattr__(
                        proposal, "body", Spoof(body) if subclass else body
                    )
                    return True

                self.owner.qualify_group = qualify
                with self.assertRaises(CellError):
                    self.owner.adopt_group(*prepared)
                self.assertEqual(self.tables(), before)

    def test_retained_callback_alias_cannot_change_later_transaction(self):
        prepared = self.prepare()
        exposed = []

        def qualify(proposal, qualification):
            exposed.append(proposal)
            return True

        original_begin = self.owner._begin

        def interleaved_begin():
            original_begin()
            if exposed:
                record = exposed[0].record()
                record["operation_id"] = "unqualified:alias"
                object.__setattr__(
                    exposed[0], "body", GroupProposal.from_record(record).body
                )

        self.owner.qualify_group = qualify
        self.owner._begin = interleaved_begin
        try:
            receipt = self.owner.adopt_group(*prepared)
        finally:
            self.owner._begin = original_begin
        self.assertEqual(
            (receipt["operation_id"], receipt["proposal_digest"]),
            (prepared[0].record()["operation_id"], prepared[0].digest),
        )

    def test_initial_run_pin_cannot_be_silently_upgraded_or_deleted(self):
        self.create_run("pinned", ["mem"])
        prepared = self.prepare()
        self.adopt(prepared)
        self.owner.db.execute(
            "UPDATE population_run_composition SET pin_digest=? WHERE run_id='pinned'",
            (self.owner.composition_snapshot()["digest"],),
        )
        with self.assertRaisesRegex(CellError, "pin is missing or changed"):
            CellOwner(self.path)
        self.owner.db.execute(
            "DELETE FROM population_run_composition WHERE run_id='pinned'"
        )
        with self.assertRaisesRegex(CellError, "immutable composition pin"):
            self.create_run("pinned", ["pred"])

    def test_failed_manage_rolls_back_cache_and_database(self):
        # An actual checkpoint insertion failure must not poison the same owner.
        other_path = Path(self.directory.name) / "other.sqlite"
        other = CellOwner(other_path, population=self.plan)
        self.addCleanup(other.close)
        self.create_run("bootstrap", owner=other)
        other.db.execute(
            "CREATE TEMP TRIGGER reject_anchor BEFORE INSERT ON checkpoints BEGIN SELECT RAISE(ABORT,'anchor failed'); END"
        )
        with self.assertRaisesRegex(sqlite3.IntegrityError, "anchor failed"):
            other.manage_composition(digest("other-circuit"))
        self.assertEqual(
            other.db.execute("SELECT count(*) FROM population_composition").fetchone()[
                0
            ],
            0,
        )
        other.db.execute("DROP TRIGGER reject_anchor")
        self.assertEqual(
            other.manage_composition(digest("other-circuit"))["generation"], 0
        )


class CellOwnerConstructionTests(unittest.TestCase):
    """Selected regressions from 8feb8a0e732cf088f58d50f15b29475f2bd0ceca."""

    def test_failed_construction_releases_real_connection(self):
        for stage, rollback_fails, close_fails in (
            ("schema", False, False),
            ("begin", False, False),
            ("settings", False, False),
            ("settings", True, False),
            ("settings", True, True),
        ):
            with self.subTest(stage=stage, rollback=rollback_fails, close=close_fails):
                primary = sqlite3.OperationalError("injected " + stage)
                rollback_error = (
                    sqlite3.OperationalError("injected rollback")
                    if rollback_fails
                    else None
                )
                close_error = (
                    sqlite3.OperationalError("injected close") if close_fails else None
                )
                events, connections = [], []
                original_connect = sqlite3.connect

                class ObservedConnection(sqlite3.Connection):
                    def executescript(self, sql):
                        events.append("schema")
                        if stage == "schema":
                            raise primary
                        return super().executescript(sql)

                    def execute(self, sql, *args):
                        if sql == "BEGIN IMMEDIATE":
                            events.append("begin")
                            if stage == "begin":
                                raise primary
                        elif (
                            sql == "SELECT limits FROM owner_settings WHERE singleton=1"
                        ):
                            events.append("settings")
                            if stage == "settings":
                                raise primary
                        return super().execute(sql, *args)

                    def rollback(self):
                        events.append("rollback")
                        if rollback_error:
                            raise rollback_error
                        return super().rollback()

                    def close(self):
                        events.append("close")
                        super().close()
                        if close_error:
                            raise close_error

                def connect(*args, **kwargs):
                    connection = original_connect(
                        *args, factory=ObservedConnection, **kwargs
                    )
                    connections.append(connection)
                    return connection

                try:
                    with patch(
                        "hepta_cells.lifecycle.sqlite3.connect", side_effect=connect
                    ):
                        with self.assertRaises(sqlite3.OperationalError) as caught:
                            CellOwner(":memory:")
                    self.assertIs(
                        caught.exception, close_error or rollback_error or primary
                    )
                    if close_error:
                        self.assertIs(close_error.__context__, rollback_error)
                    if rollback_error:
                        self.assertIs(rollback_error.__context__, primary)
                    expected = (
                        ["schema"]
                        + ([] if stage == "schema" else ["begin"])
                        + (["settings"] if stage == "settings" else [])
                        + ["rollback", "close"]
                    )
                    self.assertEqual(events, expected)
                    self.assertEqual(len(connections), 1)
                    with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
                        sqlite3.Connection.execute(connections[0], "SELECT 1")
                finally:
                    for connection in connections:
                        sqlite3.Connection.close(connection)

    def test_successful_construction_preserves_explicit_connection_lifetime(self):
        owner = CellOwner(":memory:")
        try:
            self.assertEqual(tuple(owner.db.execute("SELECT 1").fetchone()), (1,))
            self.assertIsNone(owner.population_plan)
        finally:
            owner.close()
        with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
            owner.db.execute("SELECT 1")


if __name__ == "__main__":
    unittest.main()
