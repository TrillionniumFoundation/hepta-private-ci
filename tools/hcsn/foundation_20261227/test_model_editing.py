"""Whole-model preservation, conflict rejection, and edited-head persistence."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools.hcsn.foundation_20261227.editor import apply
from tools.hcsn.foundation_20261227.model import StructuredStem
from tools.hcsn.foundation_20261227.program import write_model


class ModelEditingLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="hcsn-editor-tests-")
        cls.directory = Path(cls.temporary.name) / "model"
        write_model(cls.directory, "smoke", chunk_bytes=1 << 20)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_edit_is_local_and_roundtrip_preserves_actual_behavior(self):
        model = StructuredStem(self.directory)
        original_heads = model.heads.copy()
        original_digest = model.model_digest
        event = np.array([.27, -.31, .64, .43])
        state = model.step("LEARN", event)["state"]
        snapshot = model.snapshot(state)
        rng = np.random.default_rng(802317)
        inputs = rng.uniform([-1, -1, 0, 0], [1, 1, 1, 1], size=(23, 4))
        old_learning = [model.field("LEARN", value) for value in inputs]
        old_control = [model.field("CTRL", value) for value in inputs]
        basis = np.eye(14)
        key = basis[:, 6:7]
        target = original_heads[6].astype(np.float64) @ key
        # Explicit rule: learning score receives +0.25 times uncertainty.
        target[10, 0] += .25
        protected = np.delete(basis, 6, axis=1)
        head, _ = apply(original_heads[6], key, target, protected)
        model.heads[6] = head
        model.generation += 1
        self.assertNotEqual(model.model_digest, original_digest)
        with self.assertRaises(ValueError):
            model.restore(snapshot)
        for value, learning, control in zip(inputs, old_learning, old_control):
            edited = model.field("LEARN", value)
            expected = learning.copy()
            expected[10] += .25 * learning[6]
            np.testing.assert_allclose(edited, expected, rtol=0, atol=2e-12)
            np.testing.assert_array_equal(model.field("CTRL", value), control)

        patch = Path(self.temporary.name) / "edited-heads.json"
        model.save_heads(patch)
        loaded = StructuredStem(self.directory)
        loaded.load_heads(patch)
        self.assertEqual(loaded.model_digest, model.model_digest)
        self.assertEqual(loaded.generation, model.generation)
        for value in inputs:
            np.testing.assert_array_equal(loaded.field("LEARN", value),
                                          model.field("LEARN", value))

        # Reversing exactly this in-memory edit restores the old version/state.
        model.heads = original_heads.copy()
        model.generation = 0
        self.assertEqual(model.model_digest, original_digest)
        restored = model.restore(snapshot)
        self.assertEqual(restored.as_tuple(), (state["x"], state["v"], state["b"]))
        for value, learning in zip(inputs, old_learning):
            np.testing.assert_array_equal(model.field("LEARN", value), learning)
        # Base checkpoint remained unchanged across editing and persistence.
        self.assertEqual(StructuredStem(self.directory).model_digest, original_digest)

    def test_corrupted_patch_rejects_without_changing_live_coefficients(self):
        model = StructuredStem(self.directory)
        path = Path(self.temporary.name) / "tampered-heads.json"
        payload = model.save_heads(path)
        original_heads = model.heads.copy()
        original_digest = model.model_digest
        payload["heads"][0][0][0] += .5
        path.write_text(json.dumps(payload))
        with self.assertRaises(ValueError):
            model.load_heads(path)
        np.testing.assert_array_equal(model.heads, original_heads)
        self.assertEqual(model.model_digest, original_digest)


if __name__ == "__main__":
    unittest.main()
