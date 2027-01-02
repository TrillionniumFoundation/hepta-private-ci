"""Development-only boundary, provenance and refusal checks; no task holdout."""
import copy
from dataclasses import replace
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from ...numeric import forward
from ...repair import RepairRejected
from ..policy import Model
from .boundary import Target, repair_model
from .build import construct, read_json
from .evidence import canonical, digest, extract_failure


class TraceRepairDevelopmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = read_json(Path(os.environ["HEPTA_REPAIR_CONTRACT"]).read_bytes())
        cls.trace = Path(os.environ["HEPTA_REPAIR_TRACE"]).read_bytes()
        parent_path = Path(__file__).resolve().parents[1] / "xcalc_live/fixtures/parent_model.json"
        cls.parent_raw = parent_path.read_bytes()
        cls.parent = Model.loads(cls.parent_raw)
        cls.target = Target.from_dict(cls.contract["target"])

    def edit(self, parent=None, target=None, **budgets):
        return repair_model(parent or self.parent, target or self.target,
            max_changed_coordinates=budgets.get("max_changed_coordinates", 10),
            max_l1=budgets.get("max_l1", 14))

    def project(self, raw=None, **selection):
        raw = self.trace if raw is None else raw
        return extract_failure(raw, self.parent, expected_trace_sha256=digest(raw),
            **{**self.contract["failure_selector"], **selection})

    def mutate_trace(self, operation, change):
        rows = [json.loads(line) for line in self.trace.splitlines()]
        for row in rows:
            if row.get("context") == self.contract["failure_selector"]["context"] and row["operation"] == operation:
                change(row)
        return b"".join(canonical(row) for row in rows)

    def tearDown(self):
        self.assertEqual(self.parent.dumps(), self.parent_raw)

    def test_candidate_roundtrip_and_parent_protection(self):
        child, report = self.edit()
        self.assertEqual(Model.loads(child.dumps()), child)
        self.assertEqual(child.point_bytes, self.parent.point_bytes)
        actual = forward(child.program, self.target.state, self.target.event)
        self.assertEqual((actual.state, actual.output), (self.target.next_state, self.target.output))
        self.assertEqual(report["protected_transition_count"], 143)
        self.assertGreater(report["entrywise_l1"], 0)

    def test_already_satisfied_target_is_idempotent(self):
        child, _ = self.edit()
        grandchild, report = self.edit(child)
        self.assertEqual(grandchild.dumps(), child.dumps())
        self.assertEqual((report["entrywise_l1"], report["changes"]), (0, []))

    def test_empty_edit_budget_refuses_without_mutation(self):
        with self.assertRaises(RepairRejected):
            self.edit(max_changed_coordinates=0, max_l1=0)

    def test_unmatched_target_cannot_create_a_rule(self):
        target = Target((0, 0, 0, 0), self.target.event, (0, 0, 0, 0), (1, 0, 0, 0, 0, 0))
        with self.assertRaises(RepairRejected):
            self.edit(target=target)

    def test_shared_column_protection_conflict_refuses(self):
        w = self.parent.program
        col = forward(w, self.target.state, self.target.event).active.index(1)
        guard, bias = list(w.guard_weights), list(w.guard_bias)
        guard[col * (w.state_width + w.event_width) + 1] = 0
        bias[col] += 1
        broad = Model(replace(w, guard_weights=tuple(guard), guard_bias=tuple(bias)), self.parent.point_bytes)
        before = broad.dumps()
        with self.assertRaises(RepairRejected):
            self.edit(parent=broad)
        self.assertEqual(broad.dumps(), before)

    def test_rule_permutation_does_not_supply_parameter_indices(self):
        w, order = self.parent.program, tuple(reversed(range(self.parent.program.rule_count)))
        n, e, r = w.state_width, w.event_width, w.rule_count
        new_guard = tuple(v for col in order for v in w.guard_weights[col * (n + e):(col + 1) * (n + e)])
        changed = dict(guard_weights=new_guard, guard_bias=tuple(w.guard_bias[col] for col in order))
        for name, width in (("update_weights", n), ("output_weights", w.output_width)):
            changed[name] = tuple(getattr(w, name)[row * r + col] for row in range(width) for col in order)
        permuted = Model(replace(w, **changed), self.parent.point_bytes)
        child, report = self.edit(parent=permuted)
        actual = forward(child.program, self.target.state, self.target.event)
        self.assertEqual((actual.state, actual.output), (self.target.next_state, self.target.output))
        self.assertEqual(report["editable_rules"], [forward(permuted.program, self.target.state, self.target.event).active.index(1)])

    def test_alternative_goal_is_solved_from_its_values(self):
        target = Target(self.target.state, self.target.event, self.target.state, (0, 0, 0, 0, 0, 1))
        child, _ = self.edit(target=target)
        actual = forward(child.program, target.state, target.event)
        self.assertEqual((actual.state, actual.output), (target.next_state, target.output))

    def test_boolean_and_float_contract_bits_are_rejected(self):
        for value in (True, 1.0):
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                Target((value, 1, 0, 0), self.target.event, self.target.next_state, self.target.output)

    def test_full_build_never_calls_legacy_or_source_compiler(self):
        with patch("tools.hcsn.program_cell_20261231.object_tasks.policy.differentiate_recovery", side_effect=AssertionError), \
             patch("tools.hcsn.program_cell_20261231.object_tasks.policy.compile_program", side_effect=AssertionError):
            candidate, evidence, report = construct(self.parent_raw, self.trace, self.contract)
        self.assertEqual(digest(canonical(evidence)), self.contract["evidence_sha256"])
        self.assertEqual(Model.loads(candidate).identity, report["child_model_id"])

    def test_wrong_parent_identity_rejected(self):
        contract = copy.deepcopy(self.contract)
        contract["parent_model_id"] = "0" * 64
        with self.assertRaises(ValueError):
            construct(self.parent_raw, self.trace, contract)

    def test_wrong_trace_identity_rejected(self):
        with self.assertRaises(ValueError):
            extract_failure(self.trace, self.parent, expected_trace_sha256="0" * 64,
                            **self.contract["failure_selector"])

    def test_altered_raw_action_is_not_confirmed_no_effect(self):
        raw = self.mutate_trace("dispatch", lambda r: r.update(dispatched=True))
        with self.assertRaises(ValueError):
            self.project(raw)

    def test_wrong_session_and_boolean_ordinal_rejected(self):
        for name, value in (("session_id", "0" * 32), ("ordinal", True)):
            with self.subTest(name=name):
                raw = self.mutate_trace("owner_observe", lambda r: r["after"]["pending"].update({name: value}))
                with self.assertRaises(ValueError):
                    self.project(raw)

    def test_forged_parent_feedback_and_expired_dispatch_rejected(self):
        raw = self.mutate_trace("owner_feedback", lambda r: r["after"].update(state=[1, 0, 0, 0]))
        with self.assertRaises(ValueError):
            self.project(raw)
        with self.assertRaises(ValueError):
            self.project(max_age_ns=1)

    def test_duplicate_contract_keys_rejected(self):
        with self.assertRaises(ValueError):
            read_json(b'{"target":1,"target":2}')


if __name__ == "__main__":
    unittest.main()
