"""Independent-rule parity and real persisted compact-model edit lifecycles."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools.hcsn.foundation_20261227.benchmark_reference import (
    analytic_field, family_for_index, indexed_candidate)
from tools.hcsn.foundation_20261227.benchmarks import (
    evaluate_invalid_field_inputs, field_probes)
from tools.hcsn.foundation_20261227.compact import (
    CompactProgrammableStem, direct_assignments, write_compact_model)
from tools.hcsn.foundation_20261227.editor import apply


class CompactProgrammableTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hcsn-compact-tests-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.base = self.directory / "base"
        self.manifest = write_compact_model(self.base)

    def load(self, directory=None):
        model = CompactProgrammableStem(self.base if directory is None else directory)
        self.addCleanup(model.reader.close)
        return model

    def test_actual_persisted_parameters_match_independent_frozen_fields(self):
        model = self.load()
        self.assertEqual(self.manifest["counts"]["parameter_scalars"], 1438)
        self.assertEqual(self.manifest["counts"]["buffer_scalars"], 0)
        self.assertEqual(sum(tensor["numel"] for tensor in model.reader.tensors.values()), 1438)
        for case in field_probes():
            actual = model.field(family_for_index(case.role), case.coordinates)
            expected = analytic_field(case.role, case.coordinates)
            np.testing.assert_allclose(actual, expected, rtol=2e-7, atol=2e-7,
                                       err_msg=case.identifier)
        report = evaluate_invalid_field_inputs(indexed_candidate(model))
        self.assertTrue(report["all_passed"])
        self.assertEqual(report["total"], 16)

    def test_checkpoint_coefficients_control_actual_outputs(self):
        original = self.load()
        assigned = direct_assignments()["family_coefficients"]
        assigned[0, 0] += np.float32(.25)
        changed_directory = self.directory / "changed"
        write_compact_model(changed_directory,
                            explicit_overrides={"family_coefficients": assigned})
        changed = self.load(changed_directory)
        self.assertNotEqual(original.model_digest, changed.model_digest)
        self.assertEqual(changed.metadata["explicit_override_tensors"], ["family_coefficients"])
        inputs = np.random.default_rng(716413).uniform(
            [-1, -1, 0, 0], [1, 1, 1, 1], size=(61, 4))
        gain_change = float(changed.family_coefficients[0, 0]) - float(original.family_coefficients[0, 0])
        self.assertGreater(gain_change, .249999)
        for values in inputs:
            expected = original.field("PERC", values)
            expected[0] += gain_change * (values[1] - values[0]) / (1 + values[2])
            np.testing.assert_allclose(changed.field("PERC", values), expected, rtol=0, atol=2e-15)
            np.testing.assert_array_equal(changed.field("CTRL", values), original.field("CTRL", values))

    def test_actual_drive_edit_persists_changes_phase_and_rolls_back(self):
        model = self.load()
        inputs = np.random.default_rng(81009).uniform(
            [-1, -1, 0, 0], [1, 1, 1, 1], size=(128, 4))
        old_learning = [model.field("LEARN", values) for values in inputs]
        old_control = [model.field("CTRL", values) for values in inputs]
        original_digest = model.model_digest
        before = model.step("LEARN", inputs[0])["state"]
        snapshot = model.snapshot(before)
        rollback_path = self.directory / "original-heads.json"
        model.save_heads(rollback_path)

        basis = np.eye(14)
        key, anchors = basis[:, 6:7], np.delete(basis, 6, axis=1)
        target = model.heads[6].astype(np.float64) @ key
        target[0, 0] += .0625
        new_head, receipt = apply(model.heads[6], key, target, anchors)
        model.heads[6] = new_head
        model.generation += 1
        self.assertLessEqual(receipt["retention_residual"], 1e-7)
        self.assertNotEqual(model.model_digest, original_digest)
        with self.assertRaises(ValueError):
            model.restore(snapshot)
        for values, old, control in zip(inputs, old_learning, old_control):
            expected = old.copy()
            expected[0] += .0625 * values[2]
            np.testing.assert_allclose(model.field("LEARN", values), expected, rtol=0, atol=1e-15)
            np.testing.assert_array_equal(model.field("CTRL", values), control)

        patch_path = self.directory / "edited-heads.json"
        model.save_heads(patch_path)
        cold = self.load()
        cold.load_heads(patch_path)
        self.assertEqual(cold.model_digest, model.model_digest)
        for values in inputs:
            np.testing.assert_array_equal(cold.field("LEARN", values), model.field("LEARN", values))
        baseline = self.load()
        original_state = edited_state = None
        maximum_phase_change = 0.0
        for values in inputs[:64]:
            original_state = baseline.step("LEARN", values, original_state)["state"]
            edited_state = cold.step("LEARN", values, edited_state)["state"]
            maximum_phase_change = max(maximum_phase_change,
                                       abs(original_state["x"] - edited_state["x"]))
        self.assertGreater(maximum_phase_change, 1e-6)

        model.load_heads(rollback_path)
        self.assertEqual(model.model_digest, original_digest)
        self.assertEqual(model.generation, 0)
        self.assertEqual(model.restore(snapshot).as_tuple(),
                         (before["x"], before["v"], before["b"]))
        for values, old in zip(inputs, old_learning):
            np.testing.assert_array_equal(model.field("LEARN", values), old)

    def test_metadata_rejects_type_confusion_and_wrong_source(self):
        path = self.base / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["metadata"]["gradient_steps"] = False
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "specification mismatch"):
            CompactProgrammableStem(self.base)
        manifest["metadata"]["gradient_steps"] = 0
        manifest["metadata"]["compiler_source_sha256"] = "0" * 64
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "compiler source differs"):
            CompactProgrammableStem(self.base)


if __name__ == "__main__":
    unittest.main()
