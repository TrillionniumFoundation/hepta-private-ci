"""Behavioral tests for compiled weights, typed state, and genuine head edits."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools.hcsn.foundation_20261227.editor import apply
from tools.hcsn.foundation_20261227.model import StructuredStem
from tools.hcsn.foundation_20261227.program import (
    FAMILIES, fill_weights, knowledge_field, tensor_specs, write_model,
)


class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.temp.name)/"model"
        write_model(cls.path, "smoke", chunk_bytes=4096)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_arbitrary_compiler_slice_alignment(self):
        spec = tensor_specs("smoke")[0]
        complete = fill_weights(spec,0,spec.numel)
        for start,count in ((1,19),(13,3),(251,800),(spec.numel-3,3)):
            np.testing.assert_array_equal(fill_weights(spec,start,count), complete[start:start+count])

    def test_vertices_and_interior_interpolation(self):
        model = StructuredStem(self.path)
        for role in FAMILIES:
            for point in ([1,-1,0,1],[0,.5,.75,.25],[-1,1,1,0]):
                np.testing.assert_allclose(model.field(role,point), knowledge_field(role,point),atol=2e-7,rtol=1e-7)
        first = model.field("PRED",[.12,-.39,.63,.42])
        self.assertTrue(np.all(np.isfinite(first)))
        with self.assertRaises(ValueError):
            model.field("Predictor",[.12,-.39,float("nan"),.42])

    def test_cold_state_replay_and_projection(self):
        model = StructuredStem(self.path)
        point = [.6,-.2,.4,.8]
        first = model.step("Predictor",point)
        snapshot = json.loads(json.dumps(model.snapshot(first["state"])))
        restored = model.restore(snapshot)
        second = model.step("Predictor",point,first["state"])
        replay = model.step("Predictor",point,restored)
        self.assertEqual(second,replay)
        projected = model.project_cell_v1(second)
        self.assertEqual(len(projected["drive"]),len(projected["prediction"]))
        self.assertLessEqual(len(projected["drive"]),256)
        self.assertNotEqual(second["state"],first["state"])

    def test_real_weight_edit_persist_retain_revert(self):
        model = StructuredStem(self.path)
        old = model.heads.copy()
        snapshot = model.snapshot(model.initial_state())
        k = np.eye(14)[:,[6]]
        protected = np.delete(np.eye(14),6,axis=1)
        target = old[3].astype(float)@k
        target[5,0] -= .125
        edited,receipt = apply(old[3],k,target,protected)
        model.heads[3] = edited
        model.generation += 1
        self.assertEqual(receipt["changed_coefficients"],1)
        with self.assertRaises(ValueError):
            model.restore(snapshot)
        point = [.33,-.21,.37,.85]
        base = StructuredStem(self.path).field("CTRL",point)
        candidate = model.field("CTRL",point)
        self.assertAlmostEqual(candidate[5]-base[5],-.125*point[2],places=7)
        np.testing.assert_array_equal(candidate[np.arange(14)!=5],base[np.arange(14)!=5])
        path = Path(self.temp.name)/"edit.json"
        model.save_heads(path)
        loaded = StructuredStem(self.path)
        loaded.load_heads(path)
        np.testing.assert_array_equal(loaded.field("CTRL",point),candidate)
        model.heads = old
        model.generation = 0
        np.testing.assert_array_equal(model.field("CTRL",point),base)
        model.restore(snapshot)

    def test_conflict_is_rejected_without_mutation(self):
        w = np.eye(4,dtype=np.float32)
        old = w.copy()
        with self.assertRaises(ValueError):
            apply(w,np.eye(4)[:,[0]],np.ones((4,1)),np.eye(4))
        np.testing.assert_array_equal(w,old)


if __name__ == "__main__":
    unittest.main()
