"""New-stage SQLite provenance tests; no task-efficacy or training claims."""

from copy import deepcopy
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .cell_edges import CellEdgeEnvelope, CellEdgePlan
from .component_types import (
    Budget,
    CellError,
    Partition,
    PendingExecution,
    ReadbackResult,
    RequestConflict,
    StepResult,
    digest,
)
from .deterministic import NumericAlgorithm
from .edge_owner import CellEdgeOwner
from .lifecycle import CellOwner
from .population import CellSpec, LINEAGES, PopulationPlan
from .population_closure import semantic
from .population_combination import GroupQualification


class CellEdgeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "owner.sqlite"
        self.budget = Budget(max_work_units=10000, max_elapsed_ms=10000)
        self.cells = {
            role.lower(): NumericAlgorithm("dot", digest(role)) for role in LINEAGES
        }
        self.cells["mem"] = semantic(
            "mem", np.array([[0.0, 1.0], [1.0, 0.0]]), np.zeros(2)
        )
        self.rule, self.profile = (
            digest("fixture-not-training"),
            digest("trusted-fixture-only"),
        )
        draft = semantic("mem", np.array([[2.0, 0.0], [0.0, 2.0]]), np.zeros(2))
        candidate_bundle = self.cells["mem"].bundle.successor(
            "artifact:edge-fixture:successor",
            draft.bundle.components,
            digest("handcrafted-successor-not-trained"),
            self.rule,
            self.profile,
        )
        self.candidate = semantic(
            "mem", np.array([[2.0, 0.0], [0.0, 2.0]]), np.zeros(2), candidate_bundle
        )
        self.population = PopulationPlan(
            "principal:edge",
            "agent:edge",
            tuple(
                CellSpec(
                    role.lower(),
                    role,
                    "shared_semantic" if role == "MEM" else "deterministic",
                    "shared_head" if role == "MEM" else "numerical",
                    self.cells[role.lower()].identity.digest,
                    "fixture:" + role.lower(),
                    trainable="heads" if role == "MEM" else "frozen",
                    update_rule=self.rule if role == "MEM" else None,
                    evaluation_profile=self.profile if role == "MEM" else None,
                    budget=self.budget,
                )
                for role in LINEAGES
            ),
            max_plastic_cells=1,
        )
        external = {name: {"left": "vector", "right": "vector"} for name in self.cells}
        external["mem"], external["ctrl"] = {"inputs": "matrix"}, {"right": "vector"}
        self.plan = CellEdgePlan.from_record(
            dict(
                schema="hepta.cell-edge-plan.v1",
                population_digest=self.population.digest,
                external_ports=external,
                edges=[
                    dict(
                        id="mem-to-ctrl",
                        source_cell="mem",
                        source_port="logits-row",
                        selector=["logits", 0],
                        target_cell="ctrl",
                        target_port="left",
                        schema="vector",
                    )
                ],
            )
        )
        self.owner = self.make_owner(self.path)
        self.addCleanup(lambda: self.owner.close())
        self.source, self.target = self.partition("mem"), self.partition("ctrl")
        self.payload, self.external = {"inputs": [[1.0, 0.0]]}, {"right": [-1.0, 1.0]}

    def partition(self, cell, run="run"):
        return Partition(
            self.population.principal_id, self.population.agent_id, cell, run
        )

    def make_owner(self, path, install=True):
        owner = CellEdgeOwner(
            path, population=self.population, qualify_group=lambda *_: True
        )
        for name, component in self.cells.items():
            owner.create(self.partition(name, "legacy"), component, budget=self.budget)
        owner.manage_composition(self.plan.digest)
        if install:
            owner.manage_edges(self.plan)
        self.create_run(owner, "run")
        return owner

    def create_run(self, owner, run, cells=None):
        for name, component in (cells or self.cells).items():
            owner.create(self.partition(name, run), component, budget=self.budget)

    def source_receipt(self, request="source", owner=None):
        return (owner or self.owner).step(
            self.source, self.cells["mem"], request, self.payload
        )

    def envelope(self, target_request="target", source_request="source"):
        return self.owner.edge_envelope(
            self.source, source_request, self.target, target_request, "left"
        )

    def deliver(self, envelope, request="target", target=None):
        return self.owner.step_edges(
            target or self.target,
            self.cells["ctrl"],
            request,
            [envelope],
            self.external,
        )

    def proposal(self):
        proposal = self.owner.prepare_group(
            "cutover",
            self.owner.composition_snapshot(),
            [(self.source, self.candidate)],
        )
        return proposal, GroupQualification(
            proposal.digest, digest("fixture-approval-not-eval")
        )

    def cutover(self):
        proposal, qualification = self.proposal()
        return self.owner.adopt_group(
            proposal, [(self.source, self.candidate)], qualification
        )

    def counts(self):
        return tuple(
            self.owner.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in ("intents", "cell_edge_inputs")
        )

    def test_current_receipt_delivery_cold_replay_and_durable_binding(self):
        source = self.source_receipt()
        envelope = self.envelope()
        result = self.deliver(envelope)
        self.assertEqual(result["output"], {"value": 1.0})
        record = self.owner.input_record(self.target, "target")
        self.assertEqual(record["envelopes"], [envelope.record()])
        self.assertEqual(envelope.record()["source"]["receipt_digest"], digest(source))
        self.assertEqual(record["external"], self.external)
        self.assertFalse(record["effect_authority_granted"])
        before = self.counts()
        self.owner.close()
        self.owner = CellEdgeOwner(self.path)
        self.assertEqual(self.deliver(envelope), result)
        self.assertEqual(self.owner.input_record(self.target, "target"), record)
        self.assertEqual(self.counts(), before)

    def test_raw_copy_and_base_owner_bypass_have_no_intent_or_budget_effect(self):
        self.source_receipt()
        raw = {"left": [0.0, 1.0], **self.external}
        before, status = self.counts(), self.owner.status(self.target)
        with self.assertRaises(CellError):
            self.owner.step(self.target, self.cells["ctrl"], "raw", raw)
        base = CellOwner(self.path)
        try:
            with self.assertRaisesRegex(sqlite3.IntegrityError, "owner edge admission"):
                base.step(self.target, self.cells["ctrl"], "base-bypass", raw)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "owner edge admission"):
                CellOwner.step(
                    self.owner, self.target, self.cells["ctrl"], "direct-base", raw
                )
        finally:
            base.close()
        self.assertEqual(
            (self.counts(), self.owner.status(self.target)), (before, status)
        )

    def test_another_real_owner_receipt_is_not_admitted_by_matching_values(self):
        self.source_receipt()
        other = self.make_owner(Path(self.directory.name) / "other-owner.sqlite")
        try:
            self.source_receipt(owner=other)
            foreign = other.edge_envelope(
                self.source, "source", self.target, "target", "left"
            )
            self.assertEqual(
                foreign.record()["payload"], self.envelope().record()["payload"]
            )
            self.assertNotEqual(
                foreign.record()["owner_instance"],
                self.envelope().record()["owner_instance"],
            )
            before = self.counts()
            with self.assertRaises(CellError):
                self.deliver(foreign)
            self.assertEqual(self.counts(), before)
        finally:
            other.close()

    def test_durable_provenance_rows_cannot_be_edited_or_turned_into_reexecution_passes(
        self,
    ):
        self.source_receipt()
        envelope = self.envelope()
        result = self.deliver(envelope)
        before = self.counts()
        # Direct SQL is outside the public API; these corruption probes test retained guards.
        for statement in (
            "UPDATE cell_edge_policy SET digest='changed'",
            "DELETE FROM cell_edge_inputs",
            "UPDATE intents SET payload='{}' WHERE request='target'",
            "DELETE FROM intents WHERE request='target'",
        ):
            with (
                self.subTest(statement=statement),
                self.assertRaises(sqlite3.IntegrityError),
            ):
                self.owner.db.execute(statement)
        self.assertEqual(self.deliver(envelope), result)
        self.assertEqual(self.counts(), before)

    def test_self_hashed_payload_and_changed_source_target_fields_are_rejected(self):
        self.source_receipt()
        original = self.envelope().record()
        changed_payload = deepcopy(original)
        changed_payload["payload"] = [9.0, 9.0]
        changed_payload["payload_digest"] = digest(changed_payload["payload"])
        cases = [changed_payload]
        changed_numeric_encoding = deepcopy(original)
        changed_numeric_encoding["payload"] = [0, 1]
        changed_numeric_encoding["payload_digest"] = digest([0, 1])
        cases.append(changed_numeric_encoding)
        for field, value in (
            ("owner_instance", "owner:other"),
            ("composition_digest", digest("stale")),
            ("run_id", "other-run"),
        ):
            changed = deepcopy(original)
            changed[field] = value
            cases.append(changed)
        for endpoint, field, value in (
            ("source", "request_id", "missing"),
            ("source", "local_epoch", 1),
            ("source", "intent_fingerprint", digest("forged-intent")),
            ("target", "request_id", "other-target"),
        ):
            changed = deepcopy(original)
            changed[endpoint][field] = value
            cases.append(changed)
        changed = deepcopy(original)
        changed["route"]["target_port"] = "right"
        cases.append(changed)
        before = self.counts()
        for changed in cases:
            with self.subTest(changed=changed), self.assertRaises(CellError):
                self.deliver(CellEdgeEnvelope.from_record(changed))
        self.assertEqual(self.counts(), before)

    def test_old_values_stay_external_and_cross_run_internal_source_fails(self):
        self.source_receipt()
        self.create_run(self.owner, "other-run")
        with self.assertRaisesRegex(CellError, "wrong source, target port or run"):
            self.owner.edge_envelope(
                self.source,
                "source",
                self.partition("ctrl", "other-run"),
                "target",
                "left",
            )
        # Arbitrary external data remains admissible, explicitly without an internal-source claim.
        external = {"left": [0.0, 1.0], "right": [-1.0, 1.0]}
        part = self.partition("perc", "other-run")
        result = self.owner.step(
            part, self.cells["perc"], "declared-external", external
        )
        self.assertEqual(result["output"], {"value": 1.0})
        record = self.owner.input_record(part, "declared-external")
        self.assertEqual((record["external"], record["envelopes"]), (external, []))

    def test_cutover_rejects_fresh_old_envelope_but_keeps_exact_target_replay(self):
        self.source_receipt()
        envelope = self.envelope()
        result = self.deliver(envelope)
        future = self.envelope("future")
        self.cutover()
        before = self.counts()
        self.assertEqual(self.deliver(envelope), result)
        with self.assertRaises(CellError):
            self.deliver(future, "future")
        self.create_run(self.owner, "new", dict(self.cells, mem=self.candidate))
        with self.assertRaises(CellError):
            self.deliver(future, "future", self.partition("ctrl", "new"))
        with self.assertRaises(CellError):
            self.owner.step(
                self.partition("ctrl", "new"),
                self.cells["ctrl"],
                "copied-old-logits",
                {"left": [0.0, 1.0], **self.external},
            )
        self.assertEqual(self.counts(), before)
        self.assertEqual(
            CellOwner.step(
                self.owner, self.source, self.cells["mem"], "source", self.payload
            )["output"]["logits"],
            [[0.0, 1.0]],
        )
        new_source, new_target = (
            self.partition("mem", "new"),
            self.partition("ctrl", "new"),
        )
        self.owner.step(new_source, self.candidate, "new-source", self.payload)
        current = self.owner.edge_envelope(
            new_source, "new-source", new_target, "current-target", "left"
        )
        self.assertEqual(
            self.deliver(current, "current-target", new_target)["output"],
            {"value": -2.0},
        )

    def test_same_target_request_cannot_relabel_identical_values_from_another_receipt(
        self,
    ):
        self.source_receipt("first")
        self.source_receipt("second")
        first = self.envelope(source_request="first")
        second = self.envelope(source_request="second")
        self.assertEqual(first.record()["payload"], second.record()["payload"])
        result = self.deliver(first)
        before = self.counts()
        with self.assertRaises(RequestConflict):
            self.deliver(second)
        self.assertEqual(self.deliver(first), result)
        self.assertEqual(self.counts(), before)

    def test_second_connection_cutover_between_snapshot_and_prepare_is_rejected(self):
        self.source_receipt()
        envelope = self.envelope()
        proposal, qualification = self.proposal()
        other = CellEdgeOwner(self.path, qualify_group=lambda *_: True)
        try:
            begin = self.owner._begin

            def interleave():
                other.adopt_group(
                    proposal, [(self.source, self.candidate)], qualification
                )
                begin()

            before = self.counts()
            with (
                patch.object(self.owner, "_begin", side_effect=interleave),
                self.assertRaises(CellError),
            ):
                self.deliver(envelope)
            self.assertFalse(self.owner.db.in_transaction)
            self.assertEqual(self.counts(), before)
        finally:
            other.close()

    def test_pending_target_fences_group_and_reconcile_never_reinvokes(self):
        self.source_receipt()
        envelope = self.envelope()
        proposal, qualification = self.proposal()
        component, observed = self.cells["ctrl"], []
        original = component.step

        def lose_ack(*args):
            observed.append(original(*args))
            raise RuntimeError("fixture lost return after the actual numeric call")

        with patch.object(component, "step", side_effect=lose_ack):
            with self.assertRaises(PendingExecution):
                self.deliver(envelope)
            with self.assertRaises(PendingExecution):
                self.deliver(envelope)
        self.assertEqual(len(observed), 1)
        with self.assertRaises(PendingExecution):
            self.owner.historical_receipt(
                self.target, component, "target", {"left": [0.0, 1.0], **self.external}
            )
        with self.assertRaises(PendingExecution):
            self.owner.adopt_group(
                proposal, [(self.source, self.candidate)], qualification
            )
        elapsed = self.owner.attempts(self.target, "target")[0]["elapsed_ns"]
        result = self.owner.reconcile(
            self.target,
            component,
            "target",
            lambda pending: ReadbackResult(observed[0], elapsed),
        )
        self.assertEqual(self.deliver(envelope), result)
        self.assertEqual(len(observed), 1)
        self.owner.adopt_group(proposal, [(self.source, self.candidate)], qualification)

    def test_failed_prepare_rolls_back_admission_and_clears_context(self):
        self.source_receipt()
        envelope = self.envelope()
        before, status = self.counts(), self.owner.status(self.target)
        self.owner.db.execute(
            "CREATE TRIGGER edge_test_failure AFTER INSERT ON intents BEGIN SELECT RAISE(ABORT,'fixture failure'); END"
        )
        try:
            with self.assertRaisesRegex(sqlite3.IntegrityError, "fixture failure"):
                self.deliver(envelope)
        finally:
            self.owner.db.execute("DROP TRIGGER edge_test_failure")
        self.assertEqual(
            (self.counts(), self.owner.status(self.target)), (before, status)
        )
        self.assertIsNone(self.owner._edge_context)
        self.assertFalse(self.owner._edge_busy)
        self.assertEqual(self.deliver(envelope)["output"], {"value": 1.0})

    def test_reentrant_step_cannot_replace_the_staged_input(self):
        self.source_receipt()
        envelope = self.envelope()
        original, failures = self.cells["ctrl"].step, []

        def reenter(*args):
            try:
                self.owner.step(
                    self.partition("perc"),
                    self.cells["perc"],
                    "nested",
                    {"left": [1.0], "right": [1.0]},
                )
            except CellError as error:
                failures.append(str(error))
            return original(*args)

        with patch.object(self.cells["ctrl"], "step", side_effect=reenter):
            self.assertEqual(self.deliver(envelope)["output"], {"value": 1.0})
        self.assertEqual(failures, ["reentrant use of one edge owner is not supported"])
        self.assertEqual(self.counts(), (2, 2))

    def test_unregistered_identity_getter_cannot_commit_an_orphan_admission(self):
        self.source_receipt()
        envelope = self.envelope()
        owner, component, reads = self.owner, self.cells["ctrl"], []

        class Unregistered:
            @property
            def identity(self):
                reads.append("read")
                if len(reads) == 2:
                    owner.composition_snapshot()
                return component.identity

        before, status = self.counts(), self.owner.status(self.target)
        with self.assertRaisesRegex(
            CellError, "not admitted by the population registry"
        ):
            self.owner.step_edges(
                self.target, Unregistered(), "target", [envelope], self.external
            )
        self.assertEqual(
            (reads, self.counts(), self.owner.status(self.target)), ([], before, status)
        )
        self.assertEqual(self.deliver(envelope)["output"], {"value": 1.0})

    def test_pending_and_over_budget_sources_are_not_internal_inputs(self):
        with patch.object(
            self.cells["mem"], "step", side_effect=RuntimeError("unknown")
        ):
            with self.assertRaises(PendingExecution):
                self.source_receipt("pending")
        with self.assertRaises(CellError):
            self.envelope(source_request="pending")
        # Separate source partition prevents the unresolved first intent being bypassed.
        self.create_run(self.owner, "overrun")
        source, target = (
            self.partition("mem", "overrun"),
            self.partition("ctrl", "overrun"),
        )
        original = self.cells["mem"].step

        def overrun(*args):
            result = original(*args)
            return StepResult(
                result.output, result.state, self.budget.max_work_units + 1
            )

        with patch.object(self.cells["mem"], "step", side_effect=overrun):
            result = self.owner.step(source, self.cells["mem"], "overrun", self.payload)
        self.assertEqual(
            (result["status"], result["state_applied"]), ("budget_exceeded", False)
        )
        with self.assertRaises(CellError):
            self.owner.edge_envelope(source, "overrun", target, "target", "left")

    def test_untracked_preinstallation_receipt_cannot_be_promoted(self):
        other = self.make_owner(
            Path(self.directory.name) / "legacy.sqlite", install=False
        )
        try:
            original = CellOwner.step(
                other, self.source, self.cells["mem"], "legacy-untracked", self.payload
            )
            other.manage_edges(self.plan)
            before = tuple(
                other.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in ("intents", "cell_edge_inputs")
            )
            self.assertEqual(
                other.historical_receipt(
                    self.source, self.cells["mem"], "legacy-untracked", self.payload
                ),
                original,
            )
            with self.assertRaises(RequestConflict):
                other.historical_receipt(
                    self.source,
                    self.cells["mem"],
                    "legacy-untracked",
                    {"inputs": [[2.0, 0.0]]},
                )
            with self.assertRaisesRegex(CellError, "never executes"):
                other.historical_receipt(
                    self.source, self.cells["mem"], "does-not-exist", self.payload
                )
            with self.assertRaisesRegex(
                CellError, "lacks retained owner input admission"
            ):
                other.edge_envelope(
                    self.source, "legacy-untracked", self.target, "target", "left"
                )
            after = tuple(
                other.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in ("intents", "cell_edge_inputs")
            )
            self.assertEqual((before, after), ((1, 0), (1, 0)))
        finally:
            other.close()

    def test_missing_guard_and_policy_marker_fail_closed_on_reopen(self):
        self.source_receipt()
        self.owner.db.execute("DROP TRIGGER cell_edge_intent_guard")
        with self.assertRaisesRegex(CellError, "guard is missing or changed"):
            CellEdgeOwner(self.path)
        # Corruption probe, not a supported mutator: a surviving checkpoint detects metadata loss.
        for row in list(
            self.owner.db.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'cell_edge_%'"
            )
        ):
            self.owner.db.execute('DROP TRIGGER "' + row[0] + '"')
        self.owner.db.execute("DROP TABLE cell_edge_inputs")
        self.owner.db.execute("DROP TABLE cell_edge_policy")
        with self.assertRaisesRegex(CellError, "metadata is missing"):
            CellEdgeOwner(self.path)

    def test_plan_and_port_shape_mismatch_precede_component_invocation(self):
        self.source_receipt()
        envelope = self.envelope()
        before = self.counts()
        for external, envelopes in (
            ({}, [envelope]),
            ({"right": 1.0}, [envelope]),
            (self.external, []),
            (self.external, [envelope, envelope]),
        ):
            with (
                self.subTest(external=external, count=len(envelopes)),
                self.assertRaises(CellError),
            ):
                self.owner.step_edges(
                    self.target, self.cells["ctrl"], "target", envelopes, external
                )
        self.assertEqual(self.counts(), before)
        bad = self.plan.record()
        bad["external_ports"]["ctrl"]["left"] = "vector"
        with self.assertRaises(CellError):
            CellEdgePlan.from_record(bad)
        bad = self.plan.record()
        bad["edges"][0]["selector"] = ["logits", True]
        with self.assertRaises(CellError):
            CellEdgePlan.from_record(bad)
        bad = self.plan.record()
        bad["external_ports"]["perc"]["left"] = "json"
        with self.assertRaisesRegex(CellError, "cannot be replaced"):
            self.owner.manage_edges(CellEdgePlan.from_record(bad))


if __name__ == "__main__":
    unittest.main()
