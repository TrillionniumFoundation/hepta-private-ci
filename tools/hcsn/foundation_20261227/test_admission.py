"""Exact research checkpoint and head-patch admission regressions."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools.hcsn.foundation_20261227.model import StructuredStem
from tools.hcsn.foundation_20261227.program import source_identity, write_model


class ModelAdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="hcsn-admission-", dir="/tmp")
        cls.path = Path(cls.temp.name) / "checkpoint"
        write_model(cls.path, "smoke")
        cls.manifest_path = cls.path / "manifest.json"
        cls.original_manifest = cls.manifest_path.read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.manifest_path.write_bytes(self.original_manifest)

    def tearDown(self):
        self.manifest_path.write_bytes(self.original_manifest)

    def reject_metadata(self, change):
        manifest = json.loads(self.original_manifest)
        change(manifest["metadata"])
        self.manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            StructuredStem(self.path)

    def test_actual_compiler_source_loads_and_false_identity_rejects(self):
        model = StructuredStem(self.path)
        try:
            self.assertEqual(model.metadata["compiler_source_sha256"], source_identity())
            self.assertTrue(np.all(np.isfinite(model.field("PRED", [.2, -.3, .4, .5]))))
        finally:
            model.reader.close()
        for identity in ("0" * 64, "A" * 64, "short", 0, None):
            with self.subTest(identity=identity):
                self.reject_metadata(lambda meta: meta.update(compiler_source_sha256=identity))

    def test_algorithm_origin_and_count_metadata_are_enforced(self):
        changes = {
            "interpolation": "multilinear",
            "budget_axis": "uniform",
            "crease_basis": "no crease",
            "weight_origin": "unspecified",
            "gradient_steps": 1,
            "profile_parameter_count": 0,
            "maximum_coefficients_read_per_single_family_event": 1,
            "state_scalars_per_family": 4,
        }
        for key, value in changes.items():
            with self.subTest(field=key):
                self.reject_metadata(lambda meta: meta.update({key: value}))

    def test_metadata_rejects_missing_unknown_and_type_confused_fields(self):
        changes = (
            lambda meta: meta.pop("interpolation"),
            lambda meta: meta.update(extra_field="unexpected"),
            lambda meta: meta.update(gradient_steps=False),
            lambda meta: meta.update(labeled_fit_examples=0.0),
            lambda meta: meta.update(label=["smoke"]),
        )
        for change in changes:
            with self.subTest(change=change):
                self.reject_metadata(change)

    def valid_patch(self, model):
        path = Path(self.temp.name) / "valid-heads.json"
        path.unlink(missing_ok=True)
        return model.save_heads(path)

    def assert_patch_rejected_unchanged(self, model, raw):
        path = Path(self.temp.name) / "rejected-heads.json"
        path.write_text(raw)
        before = model.heads.copy()
        generation, digest = model.generation, model.model_digest
        with self.assertRaises(ValueError):
            model.load_heads(path)
        np.testing.assert_array_equal(model.heads, before)
        self.assertEqual(model.generation, generation)
        self.assertEqual(model.model_digest, digest)

    def test_patch_schema_shape_dtype_and_numeric_types_are_enforced(self):
        model = StructuredStem(self.path)
        try:
            original = self.valid_patch(model)
            changes = (
                lambda p: p.update(shape=[1]),
                lambda p: p.update(shape=[7.0, 14, 14]),
                lambda p: p.update(dtype="float64"),
                lambda p: p.update(unknown_semantic_field="unexpected"),
                lambda p: p.pop("shape"),
                lambda p: p.update(generation=True),
                lambda p: p["heads"][0][0].__setitem__(0, True),
                lambda p: p["heads"][0][0].__setitem__(0, "1.0"),
                lambda p: p["heads"][0].pop(),
            )
            for change in changes:
                with self.subTest(change=change):
                    payload = copy.deepcopy(original)
                    change(payload)
                    self.assert_patch_rejected_unchanged(model, json.dumps(payload))
        finally:
            model.reader.close()

    def test_patch_duplicate_keys_nonfinite_and_oversized_envelopes_reject(self):
        model = StructuredStem(self.path)
        try:
            valid = json.dumps(self.valid_patch(model))
            malformed = (
                valid[:-1] + ', "dtype": "float32"}',
                valid.replace("1.0", "NaN", 1),
                "[]",
                " " * ((1 << 20) + 1),
            )
            for raw in malformed:
                with self.subTest(length=len(raw), prefix=raw[:40]):
                    self.assert_patch_rejected_unchanged(model, raw)
        finally:
            model.reader.close()

    def test_explicit_local_rollback_restores_generation_without_a_production_claim(self):
        model = StructuredStem(self.path)
        try:
            snapshot = model.snapshot(model.initial_state())
            payload = self.valid_patch(model)
            point = [.6, -.2, .4, .8]
            before = model.field("CTRL", point)
            model.generation = 3
            with self.assertRaises(ValueError):
                model.restore(snapshot)
            path = Path(self.temp.name) / "rollback-heads.json"
            path.write_text(json.dumps(payload))
            model.load_heads(path)
            self.assertEqual(model.generation, 0)
            np.testing.assert_array_equal(model.field("CTRL", point), before)
            self.assertEqual(model.restore(snapshot).as_tuple(), model.initial_state().as_tuple())
        finally:
            model.reader.close()


if __name__ == "__main__":
    unittest.main()
