"""Bounded numerical and failure-path review; no tokenizer or model execution."""
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np
from scipy.special import logsumexp
import admission
import evidence
import run_actual
import runtime


class Tensor:
    def __init__(self, values, fail_install=False):
        self.values = np.asarray(values).copy()
        self.shape, self.dtype = self.values.shape, self.values.dtype
        self.requires_grad, self.grad, self.fail_install = False, None, fail_install
    def detach(self): return self
    def cpu(self): return self
    def contiguous(self): return self
    def numpy(self): return self.values
    def clone(self): return Tensor(self.values)
    def copy_(self, other): self.values[...] = other.values
    def requires_grad_(self, flag): self.requires_grad = flag
    def index_copy_(self, dimension, rows, values):
        self.values[rows[0]] = values[0]
        if self.fail_install:
            raise RuntimeError("injected failure after first actual row write")
        self.values[rows] = values


class Model:
    def __init__(self):
        self.embed_out = SimpleNamespace(weight=Tensor(np.ones((40, 128), np.float32), True))
        self.backbone, self.buffer = Tensor(np.eye(2, dtype=np.float32)), Tensor(np.zeros(1, np.float32))
        self.training = False
    def named_parameters(self): return [("embed_out.weight", self.embed_out.weight), ("backbone", self.backbone)]
    def named_buffers(self): return [("fixed_buffer", self.buffer)]
    def named_modules(self): return [("", self)]
    def parameters(self): return [value for _, value in self.named_parameters()]


class Review(unittest.TestCase):
    def test_full_vocabulary_compression_with_unwritable_labels(self):
        old = np.array([[2., -1., .5, 3.], [0., 2., -3., .4]], np.float32)
        new = old.copy()
        writable, labels = np.array([0, 2]), np.array([3, 2])
        new[:, writable] += np.array([[.7, -.8], [-.2, 1.1]], np.float32)
        stats, record = evidence.parent_statistics(np.zeros((2, 128), np.float32), old, labels, writable)
        self.assertLess(record["max_abs_partition_compression_error"], 1e-13)
        old_z = stats["log_partition"]
        new_z = logsumexp(np.column_stack((new[:, writable].astype(float), stats["frozen_logmass"])), axis=1)
        report = evidence.panel_metrics(old, new, labels)
        np.testing.assert_allclose(report["candidate_nll"], new_z-new[np.arange(2), labels], atol=1e-13)
        shift = new[:, writable].astype(float)-old[:, writable].astype(float)
        predicted_kl = new_z-old_z-np.sum(np.exp(old[:, writable]-old_z[:, None])*shift, axis=1)
        np.testing.assert_allclose(report["forward_kl"], predicted_kl, atol=1e-13)

    def test_installation_uses_f64_addition_then_single_f32_store(self):
        head, update = np.ones((40, 128), np.float32), np.zeros((128, 28), np.float64)
        update[0, 0] = 2.**-24+2.**-50
        installed, _, effective = runtime.installation_arrays(head, np.arange(28), update)
        self.assertEqual(installed[0, 0], np.nextafter(np.float32(1), np.float32(2)))
        self.assertEqual(np.float32(1)+np.float32(update[0, 0]), np.float32(1))
        self.assertEqual(effective[0, 0], 2.**-23)

    def test_partial_installation_is_restored_and_original_failure_preserved(self):
        model = Model()
        torch = SimpleNamespace(no_grad=nullcontext, from_numpy=lambda x: x)
        instance = runtime.ActualModel(model, torch, float("inf"))
        state, snapshot = instance.state_digest(), runtime.snapshot_all(model)
        head = model.embed_out.weight.numpy().copy()
        cache = dict(writable=np.arange(28), prompt=np.zeros(128, np.int64), targets=np.r_[np.ones(32, np.int64), 0])
        arm = dict(id="partial", phases={}, errors=[], evaluated=False, parent_restored=False)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_actual.evaluate_arm(instance, snapshot, head, instance.state_digest(True), cache,
                np.full((128, 28), .001, np.float64), {}, {}, {},
                dict(parent_state_sha256=state, scientific_gates={}), arm, root, 16*1024**2,
                evidence, runtime)
            self.assertEqual(instance.state_digest(), state)
            self.assertTrue(arm["parent_restored"])
            self.assertFalse(arm["scientific_success"])
            self.assertIn("injected failure", arm["errors"][0])
            with np.load(root/"partial/ACTUAL_EVIDENCE.npz", allow_pickle=False) as values:
                self.assertFalse(evidence.exact_words(values["observed_rows_before_restore"], head[:28]))
            self.assertFalse(json.loads((root/"partial/RESULTS.json").read_text())["evaluated"])

    def test_external_manifest_mismatch_precedes_import_and_data_access(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"manifest.json"
            path.write_text("{}")
            with patch.object(run_actual, "load_bound") as imported:
                with self.assertRaisesRegex(ValueError, "external sealed-manifest"):
                    run_actual.bootstrap(SimpleNamespace(manifest=path, expected_manifest_sha256="0"*64))
                imported.assert_not_called()

    def test_unsealed_template_cannot_pass_admission(self):
        with self.assertRaisesRegex(ValueError, "sealed candidate"):
            admission.validate_manifest({"schema": "pft.fresh64.sealed-candidates.v1", "status": "TEMPLATE"})

    def test_public_projection_preserves_failure_and_removes_host_locations(self):
        value = dict(complete=False, errors=['File "/home/private_user/site-packages/api.py", failure'],
                     bound_files={"/home/private_user/data/input.npz": "abc"}, arms=[{"scientific_success": False}])
        public = run_actual.public_projection(value, {"/home/private_user/data/input.npz": "input/exposed_cache"})
        self.assertNotIn("private_user", json.dumps(public))
        self.assertEqual(public["bound_files"], {"input/exposed_cache": "abc"})
        self.assertFalse(public["complete"])
        self.assertFalse(public["arms"][0]["scientific_success"])


if __name__ == "__main__":
    unittest.main()
