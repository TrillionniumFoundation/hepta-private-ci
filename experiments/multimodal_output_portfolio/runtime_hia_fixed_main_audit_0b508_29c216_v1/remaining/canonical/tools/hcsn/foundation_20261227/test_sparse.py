"""Independent local-rule execution, overlap, base binding and rollback tests."""

from dataclasses import replace
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np

from tools.hcsn.foundation_20261227.compact import (
    CompactProgrammableStem, direct_assignments, write_compact_model)
from tools.hcsn.foundation_20261227.program import FAMILIES
from tools.hcsn.foundation_20261227.qualify_sparse import declared_rule_reference, heldout_inputs
from tools.hcsn.foundation_20261227.sparse import (
    DeclaredRule, SparseResidualStem, example_rules, write_sparse_program)


class SparseResidualTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hcsn-sparse-tests-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.base_path = self.directory / "base"
        write_compact_model(self.base_path)
        self.base = CompactProgrammableStem(self.base_path)
        self.addCleanup(self.base.reader.close)
        self.program = self.directory / "rules"
        self.manifest = write_sparse_program(self.program, self.base, example_rules())

    def stem(self, program=None):
        model = SparseResidualStem(self.base_path, self.program if program is None else program)
        self.addCleanup(model.close)
        return model

    def test_unseen_inputs_role_isolation_and_exact_outside_retention(self):
        model = self.stem()
        self.assertEqual(self.manifest["counts"]["parameter_scalars"], 60)
        self.assertEqual(self.manifest["counts"]["buffer_scalars"], 9)
        self.assertEqual(model.parameter_count, 1498)
        retained, modified = 0, 0
        for role in FAMILIES:
            for values in heldout_inputs():
                original = self.base.field(role, values)
                delta = declared_rule_reference(role, values)
                actual = model.field(role, values)
                np.testing.assert_allclose(actual, original + delta, rtol=0, atol=1e-14)
                if not np.any(delta):
                    retained += 1
                    np.testing.assert_array_equal(actual, original)
                else:
                    modified += 1
                    np.testing.assert_array_equal(actual[delta == 0], original[delta == 0])
        self.assertGreater(retained, 1500)
        self.assertGreater(modified, 50)

    def test_compatible_overlap_adds_and_opposite_overlap_rejects_atomically(self):
        model = self.stem()
        values = np.array([-.75, .8, .9, .1])
        self.assertEqual(len(model.rule_activations("ACT", values)), 2)
        np.testing.assert_allclose(model.field("ACT", values) - self.base.field("ACT", values),
                                   declared_rule_reference("ACT", values), rtol=0, atol=1e-14)
        delta = np.zeros(14)
        delta[13] = -.25
        bad = replace(example_rules()[0], identifier="opposed", delta=tuple(delta))
        target = self.directory / "bad"
        original_digest = model.model_digest
        with self.assertRaisesRegex(ValueError, "opposing overlapping"):
            write_sparse_program(target, self.base, [*example_rules(), bad])
        self.assertFalse(target.exists())
        self.assertEqual(model.model_digest, original_digest)

    def test_disjoint_opposing_rules_and_distinct_roles_are_allowed(self):
        first = example_rules()[0]
        delta = np.zeros(14)
        delta[13] = -.25
        second = replace(first, identifier="disjoint", knots=((0, 0, .5), (.625, 1, 1)), delta=tuple(delta))
        third = replace(first, identifier="different_role", role="MEM", delta=tuple(delta))
        target = self.directory / "disjoint"
        write_sparse_program(target, self.base, [first, second, third])
        model = self.stem(target)
        low = [0, 0, .2, .8]
        high = [0, 0, .9, .1]
        self.assertLess(model.field("ACT", low)[13], self.base.field("ACT", low)[13])
        self.assertGreater(model.field("ACT", high)[13], self.base.field("ACT", high)[13])
        self.assertLess(model.field("MEM", high)[13], self.base.field("MEM", high)[13])

    def test_interior_tents_touch_without_conflict_and_vanish_at_shared_boundary(self):
        delta = np.zeros(14)
        delta[4] = .25
        first = DeclaredRule("positive_tent", "PRED", (2,), ((0, .25, .5),), tuple(delta),
                             "programmer:independent-interior-tent-probe", "A local positive forecast increment.")
        second = replace(first, identifier="negative_tent", knots=((.5, .75, 1),),
                         delta=tuple(-delta))
        target = self.directory / "touching"
        write_sparse_program(target, self.base, [first, second])
        model = self.stem(target)
        points = [0, .125, .25, .375, .5, .625, .75, .875, 1]
        expected = [0, .125, .25, .125, 0, -.125, -.25, -.125, 0]
        for uncertainty, increment in zip(points, expected):
            values = [.13, -.9, uncertainty, .61]
            original = self.base.field("PRED", values)
            actual = model.field("PRED", values)
            self.assertAlmostEqual(actual[4] - original[4], increment, places=14)
            if increment == 0:
                np.testing.assert_array_equal(actual, original)

    def test_real_phase_cold_reload_versions_and_identity_rollback(self):
        model = SparseResidualStem(self.base_path)
        self.addCleanup(model.close)
        old_digest = model.model_digest
        initial_snapshot = model.snapshot(model.initial_state())
        model.activate_program(self.program)
        edited_digest = model.model_digest
        self.assertNotEqual(old_digest, edited_digest)
        with self.assertRaises(ValueError):
            model.restore(initial_snapshot)
        original_state = edited_state = None
        values = [-.7, .7, .9, .1]
        for _ in range(64):
            original_state = self.base.step("ACT", values, original_state)["state"]
            edited_state = model.step("ACT", values, edited_state)["state"]
        self.assertGreater(abs(original_state["x"] - edited_state["x"]), 1e-5)
        snapshot = model.snapshot(edited_state)
        cold = self.stem()
        self.assertEqual(cold.model_digest, edited_digest)
        self.assertEqual(cold.restore(snapshot).as_tuple(), tuple(edited_state[key] for key in ("x", "v", "b")))
        np.testing.assert_array_equal(cold.field("ACT", values), model.field("ACT", values))
        revised = self.directory / "revision2"
        write_sparse_program(revised, self.base, example_rules(), revision=2)
        model.activate_program(revised)
        with self.assertRaises(ValueError):
            model.restore(snapshot)
        model.activate_program(self.program)
        self.assertEqual(model.model_digest, edited_digest)
        self.assertEqual(model.restore(snapshot).as_tuple(), cold.restore(snapshot).as_tuple())
        model.deactivate_program()
        self.assertEqual(model.model_digest, old_digest)
        self.assertEqual(model.restore(initial_snapshot).as_tuple(), self.base.initial_state().as_tuple())
        np.testing.assert_array_equal(model.field("ACT", values), self.base.field("ACT", values))

    def test_wrong_base_and_corrupted_metadata_do_not_replace_active_program(self):
        assigned = direct_assignments()["family_coefficients"]
        assigned[0, 0] += np.float32(.125)
        other_path = self.directory / "other_base"
        write_compact_model(other_path, explicit_overrides={"family_coefficients": assigned})
        with self.assertRaisesRegex(ValueError, "base binding mismatch"):
            SparseResidualStem(other_path, self.program)
        model = self.stem()
        digest = model.model_digest
        values = [-.7, .7, .9, .1]
        output = model.field("ACT", values)
        tampered = self.directory / "tampered"
        shutil.copytree(self.program, tampered)
        manifest_path = tampered / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["metadata"]["fitted_examples"] = False
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            model.activate_program(tampered)
        self.assertEqual(model.model_digest, digest)
        np.testing.assert_array_equal(model.field("ACT", values), output)

    def test_mutating_bound_base_requires_explicit_rebinding(self):
        model = self.stem()
        model.base.heads[0, 0, 0] += np.float32(.125)
        with self.assertRaisesRegex(ValueError, "base changed"):
            model.field("ACT", [0, 0, .9, .1])
        with self.assertRaisesRegex(ValueError, "base changed"):
            model.snapshot(model.cell.initial_state())

    def test_entirely_unaffected_histories_preserve_actual_phase_exactly(self):
        model = self.stem()
        for role in ("ACT", "CTRL"):
            original_state = edited_state = None
            for tick in range(32):
                values = [.3 + .1 * np.sin(.2 * tick), -.2, .3, .7]
                original = self.base.step(role, values, original_state)
                edited = model.step(role, values, edited_state)
                original_state, edited_state = original["state"], edited["state"]
                self.assertEqual(original_state, edited_state)
                for key in ("margin", "risk", "call", "outputs"):
                    self.assertEqual(original[key], edited[key])

    def test_bounds_invalid_support_and_unmarked_provenance_reject(self):
        first = example_rules()[0]
        too_large = np.zeros(14)
        too_large[13] = .75
        invalid_sets = [
            [replace(first, knots=((.8, .7, 1), (0, 0, .375)))],
            [replace(first, knots=((.625, .625, 1), (0, 0, .375)))],
            [replace(first, delta=tuple(np.zeros(14)))],
            [replace(first, source="unattributed")],
            [first, replace(first, identifier="too_large", delta=tuple(too_large))],
        ]
        for index, rules in enumerate(invalid_sets):
            target = self.directory / f"invalid_{index}"
            with self.assertRaises(ValueError):
                write_sparse_program(target, self.base, rules)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
