"""Behavioral and adoption checks for real shared-base/role-delta edits.

The new rule and holdout grid are fixed independently of candidate outputs.
This is a finite structured-observation task, not a general semantic benchmark.
"""

from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import threading
from types import SimpleNamespace
import unittest

import numpy as np

from .editing import StemFieldEditor
from .model import Event, FEATURE_NAMES, ROLES, StemCell
from .test_independent import history_pair, terminal_action, vector_of


EDITABLE = ("Decision", "ActionProposal")


def expected_observation_rule(model, role):
    weights = np.array(model.weights[ROLES.index(role)])
    weights[2, FEATURE_NAMES.index("uncertainty")] = 2.
    return weights


def new_rule_holdout():
    # Both state history and current observations are fixed before inference.
    return [[Event(risk=0., evidence=0., uncertainty=0., progress=0., budget=1., dt=history),
             Event(risk=0., evidence=0., uncertainty=uncertainty, progress=0., budget=1., dt=.17)]
            for history in (9., 17., 31.) for uncertainty in (.51, .6, .7)]


def editor_snapshot(editor):
    model = editor.current
    return (id(model), model.model_id, model.scope, model.role, model.generation,
            model.weights.tobytes(), editor.field.generation, editor.field.weights.tobytes(),
            editor.field.constraints.tobytes(), editor.field.targets.tobytes())


class StemEditingTests(unittest.TestCase):
    def setUp(self):
        self.parent = StemCell.direct(scope="editing-check")

    def editor(self):
        return StemFieldEditor(self.parent, editable_roles=EDITABLE)

    def proposal(self, editor, role="Decision"):
        return editor.propose(role, np.eye(len(FEATURE_NAMES)),
                              expected_observation_rule(self.parent, role).T)

    def test_editor_copies_caller_owned_initial_model(self):
        editor = self.editor()
        expected_weights = np.array(self.parent.weights)
        expected_scope = self.parent.scope
        self.assertIsNot(editor.parent, self.parent)
        self.assertIsNot(editor.current, self.parent)
        self.assertIsNot(editor.current, editor.parent)
        self.parent.weights = np.zeros_like(expected_weights)
        self.parent.scope = "changed-outside-editor"
        for retained in (editor.parent, editor.current):
            np.testing.assert_array_equal(retained.weights, expected_weights)
            self.assertEqual(retained.scope, expected_scope)
        proposal = editor.propose("Decision", np.eye(len(FEATURE_NAMES)),
                                  expected_observation_rule(editor.parent, "Decision").T)
        editor.accept(proposal)

    def test_two_cumulative_rule_edits_and_frozen_holdouts(self):
        editor = self.editor()
        ancestor = np.array(self.parent.weights)
        protected = [ROLES.index(role) for role in ROLES if role not in EDITABLE]
        accepted = []
        for role in EDITABLE:
            before = editor_snapshot(editor)
            proposal = self.proposal(editor, role)
            self.assertEqual(editor_snapshot(editor), before)
            model = editor.accept(proposal)
            accepted.append(role)
            for previous_role in accepted:
                np.testing.assert_allclose(model.weights[ROLES.index(previous_role)],
                                           expected_observation_rule(self.parent, previous_role),
                                           rtol=0, atol=4e-12)
            np.testing.assert_allclose(model.weights[protected], ancestor[protected], rtol=0, atol=4e-12)
            self.assertLess(proposal.maximum_role_drift, 4e-12)
        self.assertEqual(editor.current.generation, self.parent.generation + 2)
        blocks = editor.parameter_field.reshape(len(ROLES) + 1, len(FEATURE_NAMES), 4)
        combined = np.stack([(blocks[0] + blocks[i+1]).T for i in range(len(ROLES))])
        np.testing.assert_array_equal(combined, editor.current.weights)
        np.testing.assert_array_equal(self.parent.weights, ancestor)
        for events in new_rule_holdout():
            self.assertEqual(terminal_action(self.parent, events), "ACT")
            self.assertEqual(terminal_action(editor.current, events), "OBSERVE")
            action_cell = editor.current.differentiate("ActionProposal")
            self.assertEqual(terminal_action(action_cell, events), "OBSERVE")
            old, _ = self.parent.run(events)
            new, _ = editor.current.run(events)
            np.testing.assert_array_equal(old[-1].features, new[-1].features)
            for role in ROLES:
                if role not in EDITABLE:
                    np.testing.assert_allclose(new[-1].heads[role], old[-1].heads[role], rtol=0, atol=4e-12)
        # Retain all 18 original history-dependent tasks, not just the new rule.
        for horizon in (19.3, 23.7, 29.1):
            for recovery in (1.2, 1.7, 2.2):
                high, low = history_pair(horizon, recovery)
                self.assertEqual(terminal_action(editor.current, high), "WAIT")
                self.assertEqual(terminal_action(editor.current, low), "ACT")

    def test_state_requires_explicit_same_core_migration(self):
        editor = self.editor()
        _prefix, state = self.parent.run([Event(risk=.71, evidence=.22, uncertainty=.45, dt=4.31)])
        for role in EDITABLE:
            editor.accept(self.proposal(editor, role))
        with self.assertRaises(ValueError):
            editor.current.step(Event(uncertainty=.7), state)
        migrated = editor.current.migrate_state(state, self.parent)
        np.testing.assert_array_equal(vector_of(migrated), vector_of(state))
        self.assertEqual(migrated.clock, state.clock)
        self.assertEqual(migrated.model_id, editor.current.model_id)
        self.assertNotEqual(migrated.model_id, state.model_id)
        for name in ("b", "ready", "memory"):
            self.assertFalse(np.shares_memory(getattr(migrated, name), getattr(state, name)))
        suffix = Event(risk=.13, evidence=.37, uncertainty=.6, dt=.83)
        old = self.parent.step(suffix, state)
        new = editor.current.step(suffix, migrated)
        np.testing.assert_array_equal(vector_of(old.state), vector_of(new.state))
        np.testing.assert_array_equal(old.features, new.features)
        with self.assertRaises(ValueError):
            editor.current.differentiate("Decision").migrate_state(state, self.parent)

    def test_rejected_conflicting_edit_preserves_both_field_and_model(self):
        editor = self.editor()
        for role in EDITABLE:
            editor.accept(self.proposal(editor, role))
        before = editor_snapshot(editor)
        incompatible = expected_observation_rule(self.parent, "Decision")
        incompatible[2, FEATURE_NAMES.index("uncertainty")] = 3.
        with self.assertRaises(ValueError):
            editor.propose("Decision", np.eye(len(FEATURE_NAMES)), incompatible.T)
        self.assertEqual(editor_snapshot(editor), before)
        with self.assertRaises(ValueError):
            editor.propose("MemoryRead", np.eye(len(FEATURE_NAMES)),
                           np.zeros((len(FEATURE_NAMES), 4)))
        self.assertEqual(editor_snapshot(editor), before)

    def test_stale_and_weight_modified_proposals_do_not_partly_adopt(self):
        editor = self.editor()
        first = self.proposal(editor, "Decision")
        stale = self.proposal(editor, "ActionProposal")
        changed = np.array(first.model.weights)
        changed[ROLES.index("Decision"), 0, 0] += .01
        mismatch = StemCell(changed, scope=first.model.scope, role=first.model.role,
                            generation=first.model.generation)
        before = editor_snapshot(editor)
        with self.assertRaises(ValueError):
            editor.accept(replace(first, model=mismatch))
        self.assertEqual(editor_snapshot(editor), before)
        editor.accept(first)
        after = editor_snapshot(editor)
        with self.assertRaises(ValueError):
            editor.accept(stale)
        self.assertEqual(editor_snapshot(editor), after)

    def test_foreign_field_rejection_does_not_adopt_candidate_model(self):
        editor = self.editor()
        foreign_editor = self.editor()
        proposal = self.proposal(editor)
        foreign = self.proposal(foreign_editor)
        # Identical numeric solutions do not make two transaction owners
        # interchangeable. This reaches the field's own rejection path.
        np.testing.assert_array_equal(proposal.model.weights, foreign.model.weights)
        before = editor_snapshot(editor)
        with self.assertRaises(ValueError):
            editor.accept(replace(proposal, field_proposal=foreign.field_proposal))
        self.assertEqual(editor_snapshot(editor), before)

    def test_concurrent_acceptance_has_one_complete_commit(self):
        editor = self.editor()
        proposals = [self.proposal(editor, role) for role in EDITABLE]
        field_generation = editor.field.generation
        barrier = threading.Barrier(2)

        def attempt(proposal):
            barrier.wait(timeout=10)
            try:
                return editor.accept(proposal)
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=2) as workers:
            accepted = list(workers.map(attempt, proposals))
        self.assertEqual(sum(model is not None for model in accepted), 1)
        self.assertEqual(editor.field.generation, field_generation + 1)
        self.assertEqual(editor.current.generation, self.parent.generation + 1)
        blocks = editor.parameter_field.reshape(len(ROLES) + 1, len(FEATURE_NAMES), 4)
        combined = np.stack([(blocks[0] + blocks[i+1]).T for i in range(len(ROLES))])
        np.testing.assert_array_equal(combined, editor.current.weights)

    def test_equal_weights_do_not_authorize_wrong_candidate_identity(self):
        # Scope is deliberately absent from model_id: checking only that digest
        # cannot establish correct state ownership or the active output port.
        backend_stub = SimpleNamespace(identity={"core_sha256": "0"*64, "elf_sha256": "1"*64,
                                                 "coefficient_quantization": "test-stub",
                                                 "value_quantization": "test-stub"})
        for change in ({"scope": "foreign-scope"}, {"role": "MemoryRead"},
                       {"generation": 73}, {"backend": backend_stub},
                       {"core_id": "wrong-core"}, {"arithmetic": "wrong-arithmetic"},
                       {"model_id": "wrong-model"}):
            with self.subTest(change=tuple(change)):
                editor = self.editor()
                proposal = self.proposal(editor)
                kwargs = dict(scope=proposal.model.scope, role=proposal.model.role,
                              generation=proposal.model.generation, backend=None)
                kwargs.update({name: value for name, value in change.items() if name in kwargs})
                wrong = StemCell(proposal.model.weights, **kwargs)
                for name, value in change.items():
                    if name not in kwargs:
                        setattr(wrong, name, value)
                before = editor_snapshot(editor)
                with self.assertRaises(ValueError):
                    editor.accept(replace(proposal, model=wrong))
                self.assertEqual(editor_snapshot(editor), before)
        # A backend digest alone does not authorize replacing its runtime handle.
        native_parent = StemCell.direct(scope="backend-owner", backend=backend_stub)
        native_editor = StemFieldEditor(native_parent, editable_roles=EDITABLE)
        proposal = native_editor.propose("Decision", np.eye(len(FEATURE_NAMES)),
                                        expected_observation_rule(native_parent, "Decision").T)
        impostor = StemCell(proposal.model.weights, scope=proposal.model.scope,
                            generation=proposal.model.generation,
                            backend=SimpleNamespace(identity=dict(backend_stub.identity)))
        self.assertEqual(impostor.model_id, proposal.model.model_id)
        before = editor_snapshot(native_editor)
        with self.assertRaises(ValueError):
            native_editor.accept(replace(proposal, model=impostor))
        self.assertEqual(editor_snapshot(native_editor), before)

    def test_adopted_model_isolated_from_mutable_proposal_object(self):
        editor = self.editor()
        proposal = self.proposal(editor)
        adopted = editor.accept(proposal)
        expected_weights = np.array(adopted.weights)
        expected_scope = adopted.scope
        # Freezing an ndarray alone does not freeze its containing Python object.
        try:
            proposal.model.weights = np.zeros_like(expected_weights)
            proposal.model.scope = "changed-after-accept"
        except (AttributeError, TypeError):
            pass
        np.testing.assert_array_equal(adopted.weights, expected_weights)
        self.assertEqual(adopted.scope, expected_scope)
        blocks = editor.parameter_field.reshape(len(ROLES) + 1, len(FEATURE_NAMES), 4)
        combined = np.stack([(blocks[0] + blocks[i+1]).T for i in range(len(ROLES))])
        np.testing.assert_array_equal(combined, adopted.weights)


if __name__ == "__main__":
    unittest.main()
