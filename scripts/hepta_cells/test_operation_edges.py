"""Operation protocol tests, separate from the frozen E4/E6 experiment data."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

from .cell_edges import CellEdgePlan
from .component_types import CellError, PendingExecution, RequestConflict, digest
from .deterministic import NumericAlgorithm
from .edge_owner import CellEdgeOwner
from .lifecycle import CellOwner
from .operation_edge_owner import CellOperationOwner
from .operation_edges import CellOperationEnvelope, CellOperationPlan
from .operation_test_support import BUDGET, TOTAL, OperationFixture
from .population_combination import GroupQualification


class OperationEdgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.fixture = OperationFixture(Path(self.temp.name))
        self.addCleanup(self.fixture.close)

    def counts(self, fixture=None):
        owner = (fixture or self.fixture).owner
        return tuple(
            owner.db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
            for name in ("intents", "cell_edge_inputs")
        )

    def additional(self, name, **kwargs):
        root = Path(self.temp.name) / name
        root.mkdir()
        fixture = OperationFixture(root, **kwargs)
        self.addCleanup(fixture.close)
        return fixture

    def test_complete_seven_role_ports_share_temporal_state_and_exact_local_action(
        self,
    ):
        f = self.fixture
        receipts = f.prepare_readouts()
        verified, action = f.verify(), f.act()
        self.assertEqual(
            action["output"],
            {
                "recorded_local_action": receipts["ctrl"]["output"]["action"],
                "external_effects": 0,
            },
        )
        self.assertTrue(verified["output"]["passed"])
        before = self.counts()
        self.assertEqual(f.act(), action)
        self.assertEqual(self.counts(), before)
        for mode, request in (
            ("propose_mem", "learn:mem"),
            ("propose_pred", "learn:pred"),
        ):
            self.assertTrue(f.step("learn", mode, request)["output"]["fixture_only"])
        pred = f.owner.input_record(f.part("pred"), "pred")
        marker = f.owner.input_record(f.part("pred"), "obs:1")
        self.assertEqual(
            (pred["mode"], pred["predecessor"]["mode"], marker["predecessor"]["mode"]),
            ("predict", "observe_marker", "observe_cue"),
        )
        self.assertEqual(
            pred["predecessor"]["receipt_digest"], digest(receipts["observe_marker"])
        )
        self.assertEqual(pred["constants"], {"operation": "predict", "action": [0.0]})
        self.assertEqual(
            tuple(
                receipts[key]["output"]["cursor"]
                for key in ("observe_cue", "observe_marker", "pred")
            ),
            (1, 2, 2),
        )
        self.assertEqual(
            f.owner.input_record(f.part("verify"), "effect:one")["context"],
            {"action_partition": f.part("act").digest, "action_request": "effect:one"},
        )
        with sqlite3.connect(f.root / "tools.sqlite") as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM operations").fetchone()[0], 1
            )
            self.assertEqual(
                db.execute("SELECT count(*) FROM fixture_proposals").fetchone()[0], 2
            )
        self.assertEqual(
            (len(f.population.cells), sum(spec.plastic for spec in f.population.cells)),
            (7, 2),
        )

    def test_predecessor_modes_and_operation_constants_are_owner_enforced(self):
        f = self.fixture
        before = self.counts()
        with self.assertRaisesRegex(CellError, "preceding committed mode"):
            f.step("pred", "predict", "too-early")
        with self.assertRaisesRegex(CellError, "constants cannot be overridden"):
            f.step("pred", "predict", "override", external={"operation": "observe"})
        with self.assertRaises(CellError):
            f.step("pred", "not-a-mode", "unknown")
        self.assertEqual(self.counts(), before)
        f.step("perc", "input", "cue", external={"inputs": [[0.8, 0.0]]})
        f.step("perc", "marker", "marker")
        with self.assertRaisesRegex(CellError, "preceding committed mode"):
            f.step(
                "pred",
                "observe_marker",
                "wrong-order",
                edges=[("perc", "marker", "observation")],
            )
        f.step("pred", "observe_cue", "obs:0", edges=[("perc", "cue", "observation")])
        f.step(
            "pred", "observe_marker", "obs:1", edges=[("perc", "marker", "observation")]
        )
        f.step("pred", "predict", "pred")
        with self.assertRaisesRegex(CellError, "predecessor mode/state/epoch"):
            f.step(
                "pred",
                "observe_marker",
                "marker-again",
                edges=[("perc", "marker", "observation")],
            )

    def test_same_payload_different_mode_cannot_relabel_one_request(self):
        def alias(record):
            record["cells"]["perc"]["alias_input"] = deepcopy(
                record["cells"]["perc"]["input"]
            )

        f = self.additional("alias", customize=alias)
        payload = {"inputs": [[0.8, 0.0]]}
        receipt = f.step("perc", "input", "one", external=payload)
        before = self.counts(f)
        with self.assertRaises(RequestConflict):
            f.step("perc", "alias_input", "one", external=payload)
        self.assertEqual(f.step("perc", "input", "one", external=payload), receipt)
        self.assertEqual(self.counts(f), before)

    def test_source_mode_impersonation_and_rehashed_payload_are_rejected(self):
        f = self.fixture
        f.step("perc", "input", "cue", external={"inputs": [[0.8, 0.0]]})
        f.step("perc", "marker", "marker")
        with self.assertRaisesRegex(CellError, "wrong mode"):
            f.owner.edge_envelope(
                f.part("perc"),
                "marker",
                f.part("mem"),
                "mem",
                "inputs",
                target_mode="infer",
            )
        original = f.owner.edge_envelope(
            f.part("perc"), "cue", f.part("mem"), "mem", "inputs", target_mode="infer"
        ).record()
        cases = []
        for endpoint, key, value in (
            ("source", "mode", "marker"),
            ("target", "mode", "other"),
            ("source", "local_epoch", 1),
        ):
            changed = deepcopy(original)
            changed[endpoint][key] = value
            cases.append(changed)
        changed = deepcopy(original)
        changed["payload"], changed["payload_digest"] = (
            [[7.0, 7.0]],
            digest([[7.0, 7.0]]),
        )
        cases.append(changed)
        before = self.counts()
        for value in cases:
            with self.subTest(value=value), self.assertRaises(CellError):
                f.owner.step_mode(
                    f.part("mem"),
                    f.cells["mem"],
                    "mem",
                    "infer",
                    envelopes=[CellOperationEnvelope.from_record(value)],
                )
        self.assertEqual(self.counts(), before)

    def test_other_run_observations_cannot_supply_current_predecessor(self):
        f = self.fixture
        f.prepare_readouts()
        f.create_run("fresh")
        with self.assertRaises(CellError):
            f.owner.edge_envelope(
                f.part("perc"),
                "cue",
                f.part("pred", "fresh"),
                "obs:0",
                "observation",
                target_mode="observe_cue",
            )
        f.step("perc", "input", "cue", external={"inputs": [[0.8, 0.0]]}, run="fresh")
        f.step("perc", "marker", "marker", run="fresh")
        with self.assertRaisesRegex(CellError, "preceding committed mode"):
            f.step(
                "pred",
                "observe_marker",
                "obs:1",
                edges=[("perc", "marker", "observation")],
                run="fresh",
            )
        with self.assertRaisesRegex(CellError, "constants cannot be overridden"):
            f.step(
                "pred",
                "predict",
                "pred",
                run="fresh",
                external={
                    "predecessor": f.owner.input_record(f.part("pred"), "pred")[
                        "predecessor"
                    ]
                },
            )
        f.step(
            "pred",
            "observe_cue",
            "obs:0",
            edges=[("perc", "cue", "observation")],
            run="fresh",
        )
        f.step(
            "pred",
            "observe_marker",
            "obs:1",
            edges=[("perc", "marker", "observation")],
            run="fresh",
        )
        self.assertEqual(
            f.step("pred", "predict", "pred", run="fresh")["output"]["cursor"], 2
        )

    def test_metadata_ports_cannot_splice_two_original_receipts(self):
        def repeated_verifier(record):
            record["cells"]["verify"]["check"]["after"].append("check")

        f = self.additional("two-verifications", customize=repeated_verifier)
        f.prepare_readouts()
        f.verify("effect:one")
        f.verify("effect:two")
        before = self.counts(f)
        with self.assertRaisesRegex(CellError, "same original receipt"):
            f.step(
                "act",
                "record",
                "effect:one",
                edges=[
                    ("ctrl", "ctrl", "action"),
                    ("verify", "effect:one", "verify_partition"),
                    ("verify", "effect:two", "verify_request"),
                ],
            )
        self.assertEqual(self.counts(f), before)
        self.assertEqual(f.act()["status"], "committed")

    def test_original_verify_exact_action_request_binding_still_rejects(self):
        f = self.fixture
        f.prepare_readouts()
        f.verify()
        with self.assertRaises(PendingExecution) as raised:
            f.act(request="wrong-target", verify_request="effect:one")
        self.assertIn("another action operation", str(raised.exception.__cause__))
        with sqlite3.connect(f.root / "tools.sqlite") as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM operations").fetchone()[0], 0
            )
        self.assertEqual(f.owner.status(f.part("act"))["pending"], ["wrong-target"])

    def test_fixed_decision_matches_original_arithmetic_and_old_operations(self):
        decision = NumericAlgorithm("logit_margin_sum_decision", digest("decision"))
        dot = NumericAlgorithm("dot", digest("dot"))
        self.assertEqual(
            dot.identity.configuration_digest,
            "7f09dacfd7710b6a8bd24a7a06c4414c223af0753b899a6849a246f5a3fe38be",
        )
        self.assertNotEqual(
            decision.identity.configuration_digest, dot.identity.configuration_digest
        )
        for mem, pred in (
            ([1.0, 2.0], [0.0, 3.0]),
            ([2.0, 1.0], [3.0, 0.0]),
            ([1.0, 2.0], [2.0, 1.0]),
        ):
            with self.subTest(mem=mem, pred=pred):
                original = dot.step(
                    {"left": [mem[1] - mem[0], pred[1] - pred[0]], "right": [1.0, 1.0]},
                    dot.initial_state(),
                    None,
                )
                value = decision.step(
                    {"mem_logits": mem, "pred_logits": pred},
                    decision.initial_state(),
                    None,
                )
                self.assertEqual(
                    value.output,
                    {
                        "value": original.output["value"],
                        "action": int(original.output["value"] > 0),
                    },
                )
                self.assertEqual((value.state, value.work_units), ({"calls": 1}, 7))
        mean = NumericAlgorithm("mean_variance", digest("mean"))
        self.assertEqual(
            mean.step({"values": [1, 2, 3]}, mean.initial_state(), None).output,
            {"count": 3, "mean": 2.0, "variance": 2.0 / 3.0},
        )
        with self.assertRaises(CellError):
            decision.step(
                {"mem_logits": [1], "pred_logits": [0, 1]},
                decision.initial_state(),
                None,
            )

    def test_v1_journal_stays_v1_and_raw_base_owner_cannot_bypass_v2(self):
        f = self.fixture
        with self.assertRaises(CellError):
            CellEdgeOwner(f.path, population=f.population)
        with self.assertRaisesRegex(CellError, "explicit step_mode"):
            f.owner.step(
                f.part("perc"), f.cells["perc"], "raw", {"inputs": [[1.0, 0.0]]}
            )
        base = CellOwner(f.path, population=f.population)
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                base.step(
                    f.part("perc"), f.cells["perc"], "raw", {"inputs": [[1.0, 0.0]]}
                )
        finally:
            base.close()
        self.assertEqual(self.counts(), (0, 0))
        v1 = CellEdgeOwner(f.root / "v1.sqlite", population=f.population)
        self.addCleanup(v1.close)
        external = {name: {} for name in f.cells}
        external["perc"] = {"inputs": "matrix"}
        plan = CellEdgePlan.from_record(
            {
                "schema": "hepta.cell-edge-plan.v1",
                "population_digest": f.population.digest,
                "external_ports": external,
                "edges": [
                    {
                        "id": "perc-mem",
                        "source_cell": "perc",
                        "source_port": "logits",
                        "selector": ["logits"],
                        "target_cell": "mem",
                        "target_port": "inputs",
                        "schema": "matrix",
                    }
                ],
            }
        )
        for name in f.cells:
            v1.create(
                f.part(name, "v1:legacy"),
                f.component(name, "v1:legacy"),
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        v1.manage_composition(plan.digest)
        v1.manage_edges(plan)
        for name in ("perc", "mem"):
            v1.create(
                f.part(name, "v1:run"),
                f.component(name, "v1:run"),
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        payload = {"inputs": [[0.8, 0.0]]}
        old = v1.step(f.part("perc", "v1:run"), f.cells["perc"], "source", payload)
        envelope = v1.edge_envelope(
            f.part("perc", "v1:run"),
            "source",
            f.part("mem", "v1:run"),
            "target",
            "inputs",
        )
        self.assertEqual(
            v1.step_edges(
                f.part("mem", "v1:run"), f.cells["mem"], "target", envelopes=[envelope]
            )["status"],
            "committed",
        )
        self.assertEqual(
            v1.historical_receipt(
                f.part("perc", "v1:run"), f.cells["perc"], "source", payload
            ),
            old,
        )
        with self.assertRaises(CellError):
            CellOperationOwner(f.root / "v1.sqlite", population=f.population)
        with self.assertRaisesRegex(CellError, "exact v2 envelope"):
            f.owner.step_mode(
                f.part("mem"), f.cells["mem"], "target", "infer", envelopes=[envelope]
            )

    def test_group_cutover_keeps_exact_history_and_fresh_full_graph_after_reopen(self):
        f = self.fixture
        before = f.prepare_readouts()
        candidates = f.candidates()
        proposal = f.owner.prepare_group(
            "adopt:two", f.owner.composition_snapshot(), candidates
        )
        qualification = GroupQualification(
            proposal.digest, digest("unit-test-qualification-not-independent-eval")
        )
        terminal = f.owner.adopt_group(proposal, candidates, qualification)
        self.assertEqual(len(terminal["checkpoints"]), 2)
        self.assertEqual(f.step("pred", "predict", "pred"), before["pred"])
        with self.assertRaises(CellError):
            f.step("pred", "predict", "fresh-on-old-run")
        f.owner.close()
        f.owner = CellOperationOwner(
            f.path, population=f.population, qualify_group=lambda *_: True
        )
        self.assertEqual(
            f.owner.adopt_group(proposal, candidates, qualification), terminal
        )
        cells = {
            **f.cells,
            **{partition.cell_id: component for partition, component in candidates},
        }
        f.create_run("fresh", cells)
        fresh = f.prepare_readouts("fresh", cells)
        self.assertEqual(f.verify(run="fresh", cells=cells)["status"], "committed")
        action = f.act(run="fresh", cells=cells)
        self.assertEqual(
            action["output"]["recorded_local_action"], fresh["ctrl"]["output"]["action"]
        )
        self.assertNotEqual(
            f.owner.input_record(f.part("pred"), "pred")["composition_digest"],
            f.owner.input_record(f.part("pred", "fresh"), "pred")["composition_digest"],
        )

    def test_registry_preflight_and_failed_prepare_leave_no_admission(self):
        f = self.fixture
        reads = []

        class Unknown:
            @property
            def identity(self):
                reads.append(f.owner.composition_snapshot())
                return f.cells["perc"].identity

        before, status = self.counts(), f.owner.status(f.part("perc"))
        with self.assertRaises(CellError):
            f.owner.step_mode(
                f.part("perc"),
                Unknown(),
                "one",
                "input",
                external={"inputs": [[0.8, 0.0]]},
            )
        self.assertEqual(reads, [])
        self.assertEqual(
            (self.counts(), f.owner.status(f.part("perc"))), (before, status)
        )
        f.owner.db.execute(
            "CREATE TRIGGER operation_test_failure AFTER INSERT ON intents BEGIN SELECT RAISE(ABORT,'fixture prepare failure'); END"
        )
        try:
            with self.assertRaisesRegex(
                sqlite3.IntegrityError, "fixture prepare failure"
            ):
                f.step("perc", "input", "one", external={"inputs": [[0.8, 0.0]]})
        finally:
            f.owner.db.execute("DROP TRIGGER operation_test_failure")
        self.assertEqual(
            (self.counts(), f.owner.status(f.part("perc"))), (before, status)
        )
        self.assertEqual(
            f.step("perc", "input", "one", external={"inputs": [[0.8, 0.0]]})["status"],
            "committed",
        )

    def test_lost_ack_requires_original_readback_before_next_mode(self):
        f = self.additional("lost-ack", lose_ack=True)
        with self.assertRaises(PendingExecution):
            f.step("learn", "propose_mem", "learn:mem")
        with self.assertRaises(PendingExecution):
            f.step("learn", "propose_mem", "learn:mem")
        with self.assertRaises(PendingExecution):
            f.step("learn", "propose_pred", "learn:pred")
        receipt = f.owner.reconcile(
            f.part("learn"), f.cells["learn"], "learn:mem", f.cells["learn"].readback
        )
        self.assertEqual(f.step("learn", "propose_mem", "learn:mem"), receipt)
        self.assertEqual(
            f.step("learn", "propose_pred", "learn:pred")["status"], "committed"
        )
        self.assertEqual(
            f.owner.input_record(f.part("learn"), "learn:pred")["predecessor"][
                "receipt_digest"
            ],
            digest(receipt),
        )
        with sqlite3.connect(f.root / "tools.sqlite") as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM fixture_proposals").fetchone()[0], 2
            )

    def test_plan_rejects_unreachable_modes_overlap_and_host_transform(self):
        cases = []
        unreachable = self.fixture.plan.record()
        unreachable["cells"]["pred"]["observe_cue"]["after"] = ["predict"]
        cases.append(unreachable)
        overlap = self.fixture.plan.record()
        overlap["cells"]["pred"]["predict"]["external"]["operation"] = "json"
        cases.append(overlap)
        transformed = self.fixture.plan.record()
        transformed["cells"]["mem"]["infer"]["inputs"]["inputs"]["transform"] = (
            "host_callable"
        )
        cases.append(transformed)
        for record in cases:
            with self.subTest(record=record), self.assertRaises(CellError):
                CellOperationPlan.from_record(record)

    def test_older_same_epoch_source_is_allowed_but_same_value_receipt_swap_conflicts(
        self,
    ):
        def repeated_input(record):
            record["cells"]["perc"]["input"]["after"].append("input")

        f = self.additional("same-value", customize=repeated_input)
        payload = {"inputs": [[0.8, 0.0]]}
        first = f.step("perc", "input", "first", external=payload)
        second = f.step("perc", "input", "second", external=payload)
        self.assertEqual(first["output"]["logits"], second["output"]["logits"])
        receipt = f.step("mem", "infer", "target", edges=[("perc", "first", "inputs")])
        before = self.counts(f)
        with self.assertRaises(RequestConflict):
            f.step("mem", "infer", "target", edges=[("perc", "second", "inputs")])
        self.assertEqual(
            f.step("mem", "infer", "target", edges=[("perc", "first", "inputs")]),
            receipt,
        )
        self.assertEqual(self.counts(f), before)

    def test_other_connection_cutover_rechecks_retained_envelope_at_prepare(self):
        f = self.fixture
        f.prepare_readouts()
        candidates = f.candidates()
        proposal = f.owner.prepare_group(
            "peer:cutover", f.owner.composition_snapshot(), candidates
        )
        qualification = GroupQualification(
            proposal.digest, digest("unit-peer-evaluation")
        )
        f.create_run("prepared-before-cutover")
        f.step(
            "perc",
            "input",
            "cue",
            external={"inputs": [[0.8, 0.0]]},
            run="prepared-before-cutover",
        )
        envelope = f.owner.edge_envelope(
            f.part("perc", "prepared-before-cutover"),
            "cue",
            f.part("mem", "prepared-before-cutover"),
            "target",
            "inputs",
            target_mode="infer",
        )
        peer = CellOperationOwner(
            f.path, population=f.population, qualify_group=lambda *_: True
        )
        try:
            peer.adopt_group(proposal, candidates, qualification)
        finally:
            peer.close()
        before = self.counts()
        with self.assertRaises(CellError):
            f.owner.step_mode(
                f.part("mem", "prepared-before-cutover"),
                f.cells["mem"],
                "target",
                "infer",
                envelopes=[envelope],
            )
        self.assertEqual(self.counts(), before)

    def test_unapplied_budget_failure_stops_old_run_but_not_new_initial_state(self):
        def external_dot(record):
            mode = record["cells"]["ctrl"]["decide"]
            mode["external"], mode["inputs"], mode["after"] = (
                {"left": "vector", "right": "vector"},
                {},
                [None, "decide"],
            )

        f = self.additional(
            "budget-fail-stop",
            customize=external_dot,
            budgets={"ctrl": replace(BUDGET, max_work_units=3)},
            control_operation="dot",
        )
        large, small = (
            {"left": [1, 1, 1, 1], "right": [1, 1, 1, 1]},
            {"left": [1, 2], "right": [3, 4]},
        )
        receipt = f.step("ctrl", "decide", "over-budget", external=large)
        self.assertEqual(
            (
                receipt["status"],
                receipt["state_applied"],
                receipt["requires_recovery"],
                receipt["sequence"],
            ),
            ("budget_exceeded", False, False, 1),
        )
        self.assertEqual(
            f.owner.db.execute(
                "SELECT state FROM cells WHERE partition=?", (f.part("ctrl").digest,)
            ).fetchone()[0],
            '{"calls":0}',
        )
        self.assertGreater(f.owner.status(f.part("ctrl"))["remaining_work_units"], 3)
        before = self.counts(f)
        with self.assertRaisesRegex(CellError, "predecessor mode/state/epoch"):
            f.step("ctrl", "decide", "after-failure", external=small)
        self.assertEqual(
            f.step("ctrl", "decide", "over-budget", external=large), receipt
        )
        self.assertEqual(self.counts(f), before)
        f.create_run("new-after-failure")
        fresh = f.step(
            "ctrl", "decide", "small", external=small, run="new-after-failure"
        )
        self.assertEqual(
            (fresh["status"], fresh["state_applied"], fresh["output"]),
            ("committed", True, {"value": 11.0}),
        )


if __name__ == "__main__":
    unittest.main()
