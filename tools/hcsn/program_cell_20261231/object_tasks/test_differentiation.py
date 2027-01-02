"""Independent inherited-weight and exhaustive transition contracts."""
from dataclasses import replace
from itertools import product
import unittest
from unittest.mock import patch

from ..numeric import ARRAYS, DIMENSIONS, Step, forward
from . import policy
from .policy import EVENTS, Model, differentiate_recovery


class DifferentiationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        authored, _ = Model.authored(recover=False, x_fraction=.1, y_fraction=.3)
        cls.parent = Model.loads(authored.dumps())

    def test_four_numeric_changes_and_actual_parent_inheritance(self):
        before = self.parent.dumps()
        child, receipt = differentiate_recovery(self.parent)
        changes = [(field, index, old, new) for field in ARRAYS
                   for index, (old, new) in enumerate(zip(getattr(self.parent.program, field),
                                                         getattr(child.program, field))) if old != new]
        self.assertEqual(changes, [("update_weights", 4, -1, 0), ("update_weights", 37, 1, 0),
                                  ("output_weights", 4, 0, 1), ("output_weights", 48, 1, 0)])
        for field in (*DIMENSIONS, "initial_state", "guard_weights", "guard_bias"):
            self.assertEqual(getattr(child.program, field), getattr(self.parent.program, field))
        self.assertEqual(self.parent.dumps(), before)
        self.assertIsNot(child, self.parent)
        self.assertIsNot(child.program, self.parent.program)
        self.assertIs(child.point_bytes, self.parent.point_bytes)
        self.assertEqual(receipt["changed_coefficients"], 4)
        self.assertEqual(receipt["parent_model_id"], self.parent.identity)
        self.assertEqual(receipt["child_model_id"], child.identity)

    def test_all_143_protected_transitions_and_one_explicit_change(self):
        child, receipt = differentiate_recovery(self.parent)
        protected = {(tuple(item["state"]), event) for item in receipt["protected_transitions"]
                     for event in item["events"]}
        expected_protected = {(state, event) for state in product((0, 1), repeat=4) for event in EVENTS
                              if (state, event) != ((1, 1, 0, 0), "no_effect")}
        self.assertEqual(protected, expected_protected)
        self.assertEqual(len(protected), 143)
        changed = []
        for state in product((0, 1), repeat=4):
            for index, event in enumerate(EVENTS):
                old, new = forward(self.parent.program, state, index), forward(child.program, state, index)
                if (state, event) in protected:
                    self.assertEqual(new, old)
                else:
                    self.assertEqual((old.state, old.output), ((0, 0, 0, 1), (0, 0, 0, 0, 1, 0)))
                    self.assertEqual((new.state, new.output), ((1, 0, 0, 0), (1, 0, 0, 0, 0, 0)))
                    changed.append((state, event))
        self.assertEqual(changed, [((1, 1, 0, 0), "no_effect")])
        self.assertEqual(receipt["allowed_transitions"], [{"state": [1, 1, 0, 0], "event": "no_effect"}])

    def test_repeated_differentiation_is_zero_edit_and_same_identity(self):
        child, _ = differentiate_recovery(self.parent)
        repeated, receipt = differentiate_recovery(child)
        self.assertIsNot(repeated, child)
        self.assertIsNot(repeated.program, child.program)
        self.assertEqual(repeated.dumps(), child.dumps())
        self.assertEqual(receipt["edits"], [])
        self.assertEqual(receipt["changed_transitions"], [])
        self.assertEqual(receipt["changed_coefficients"], 0)
        self.assertTrue(receipt["idempotent"])

    def test_unrelated_parent_specialization_is_inherited_not_recompiled(self):
        weights = self.parent.program
        outputs = list(weights.output_weights)
        # A pre-existing task specialization changes the tick/wait rule to observe.
        outputs[5 * weights.rule_count + 10] = 0
        outputs[10] = 1
        specialized = Model(replace(weights, initial_state=(1, 0, 0, 0), output_weights=tuple(outputs)),
                            self.parent.point_bytes)
        child, _ = differentiate_recovery(specialized)
        self.assertEqual(child.program.initial_state, (1, 0, 0, 0))
        for state in ((1, 0, 0, 0), (1, 1, 0, 0)):
            self.assertEqual(forward(child.program, state, EVENTS.index("tick")),
                             forward(specialized.program, state, EVENTS.index("tick")))
        self.assertEqual(child.point_bytes, specialized.point_bytes)

    def test_differentiation_never_calls_source_or_fresh_model_compiler(self):
        with patch.object(policy, "compile_program", side_effect=AssertionError("recompile")), \
             patch.object(policy, "source", side_effect=AssertionError("source rebuild")), \
             patch.object(Model, "authored", side_effect=AssertionError("fresh model")):
            child, receipt = differentiate_recovery(self.parent)
        self.assertNotEqual(child.identity, self.parent.identity)
        self.assertEqual(receipt["changed_coefficients"], 4)

    def test_unrecognized_partial_rule_rejects_without_parent_mutation(self):
        weights = self.parent.program
        updates = list(weights.update_weights)
        updates[weights.rule_count + 4] = 0
        changed = Model(replace(weights, update_weights=tuple(updates)), self.parent.point_bytes)
        before = changed.dumps()
        with self.assertRaisesRegex(ValueError, "strict or already-recovery"):
            differentiate_recovery(changed)
        self.assertEqual(changed.dumps(), before)

    def test_shadowed_target_rule_is_not_claimed_as_effective_differentiation(self):
        weights = self.parent.program
        guard = list(weights.guard_weights)
        # First-match rule zero now handles no_effect before the intended row.
        guard[weights.state_width + EVENTS.index("cancel")] = 0
        guard[weights.state_width + EVENTS.index("no_effect")] = 1
        changed = Model(replace(weights, guard_weights=tuple(guard)), self.parent.point_bytes)
        before = changed.dumps()
        with self.assertRaisesRegex(ValueError, "shadowed"):
            differentiate_recovery(changed)
        self.assertEqual(changed.dumps(), before)


class ProgramKernelContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, _ = Model.authored()

    def test_external_kernel_called_once_without_fallback_forward(self):
        calls = []

        def kernel(weights, state, event):
            calls.append((weights, state, event))
            return Step((1, 0, 0, 0), (1, 0, 0, 0, 0, 0), (), ())

        with patch.object(policy, "forward", side_effect=AssertionError("duplicate forward")):
            result = self.model.step([0, 0, 0, 0], "start", kernel=kernel)
        self.assertEqual(result, ((1, 0, 0, 0), ("observe",)))
        self.assertEqual(calls, [(self.model.program, (0, 0, 0, 0), 0)])

    def test_bad_kernel_result_shapes_and_domains_reject(self):
        valid = Step((1, 0, 0, 0), (1, 0, 0, 0, 0, 0), (), ())
        bad = (None, replace(valid, state=(1, 0, 0)), replace(valid, output=(1, 0, 0)),
               replace(valid, state=(True, 0, 0, 0)), replace(valid, output=(2, 0, 0, 0, 0, 0)))
        for result in bad:
            with self.subTest(result=result), self.assertRaises(ValueError):
                self.model.step((0, 0, 0, 0), "start", kernel=lambda *args: result)

    def test_invalid_inputs_never_reach_external_kernel(self):
        def forbidden(*args):
            raise AssertionError("invalid input reached kernel")

        for state, event in (((0, 0, 0), "start"), ((True, 0, 0, 0), "start"),
                             ((0, 0, 0, 0), "undeclared")):
            with self.subTest(state=state, event=event), self.assertRaises(ValueError):
                self.model.step(state, event, kernel=forbidden)


if __name__ == "__main__":
    unittest.main(verbosity=2)
