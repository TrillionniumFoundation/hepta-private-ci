"""New merge regressions for the workflow's previously missing NPY target."""

import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np
import torch

from feature_shard import FeatureShardError, read_shard, write_shard


class BoundedNpyReadTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="bounded-npy-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.shard = self.root / "shard"
        self.values = torch.arange(8, dtype=torch.float32).reshape(2, 4)
        write_shard(
            self.shard,
            self.values,
            candidate="embeddinggemma2_740m",
            revision="a" * 40,
            checkpoint_inventory_sha256="b" * 64,
            ordered_source_manifest_sha256="c" * 64,
        )

    def replace_payload(self, payload, *, shape=None, raw_digest=None):
        (self.shard / "features.npy").write_bytes(payload)
        target = self.shard / "manifest.json"
        manifest = json.loads(target.read_text())
        manifest["npy_sha256"] = hashlib.sha256(payload).hexdigest()
        if shape is not None:
            manifest["shape"] = shape
        if raw_digest is not None:
            manifest["raw_feature_sha256"] = raw_digest
        target.write_text(json.dumps(manifest))
        return manifest

    def replace_array(self, array, *, allow_pickle=False):
        buffer = io.BytesIO()
        np.save(buffer, array, allow_pickle=allow_pickle)
        return self.replace_payload(
            buffer.getvalue(),
            shape=list(array.shape),
            raw_digest=hashlib.sha256(array.tobytes()).hexdigest(),
        )

    def test_valid_upper_shape_boundary_and_detached_result(self):
        array = np.arange(8 * 4096, dtype=np.float32).reshape(8, 4096)
        self.replace_array(array)
        actual, manifest = read_shard(self.shard)
        np.testing.assert_array_equal(actual.numpy(), array)
        self.assertEqual(manifest["shape"], [8, 4096])
        self.assertFalse(actual.requires_grad)
        self.assertEqual(manifest["authority"], "DENY_ALL")
        self.assertIs(manifest["production_activation_allowed"], False)
        before = (self.shard / "features.npy").read_bytes()
        actual.zero_()
        self.assertEqual((self.shard / "features.npy").read_bytes(), before)
        second, _ = read_shard(self.shard)
        np.testing.assert_array_equal(second.numpy(), array)

    def test_row_and_width_bounds_reject_rehashed_small_payloads(self):
        for shape in ((9, 1), (1, 4097), (0, 4), (2, 0)):
            with self.subTest(shape=shape):
                self.replace_array(np.zeros(shape, dtype=np.float32))
                with self.assertRaisesRegex(FeatureShardError, "noncanonical"):
                    read_shard(self.shard)

    def test_non_matrix_and_wrong_dtype_reject_rehashed_payloads(self):
        for array in (
            np.zeros(4, dtype=np.float32),
            np.zeros((1, 1, 1), dtype=np.float32),
            np.zeros((2, 4), dtype=np.float64),
            np.zeros((2, 4), dtype=np.int32),
        ):
            with self.subTest(dtype=str(array.dtype), shape=array.shape):
                self.replace_array(array)
                with self.assertRaisesRegex(FeatureShardError, "noncanonical"):
                    read_shard(self.shard)

    def test_nan_and_both_infinities_are_rejected(self):
        for invalid in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=invalid):
                array = np.zeros((2, 4), dtype=np.float32)
                array[0, 0] = invalid
                self.replace_array(array)
                with self.assertRaisesRegex(FeatureShardError, "noncanonical"):
                    read_shard(self.shard)

    def test_object_pickle_is_rejected_without_deserializing_it(self):
        self.replace_array(np.array([["untrusted"]], dtype=object), allow_pickle=True)
        with self.assertRaisesRegex(FeatureShardError, "invalid teacher feature shard"):
            read_shard(self.shard)

    def test_npz_container_is_not_accepted_as_a_single_npy(self):
        buffer = io.BytesIO()
        np.savez(buffer, features=np.zeros((2, 4), dtype=np.float32))
        self.replace_payload(buffer.getvalue())
        with self.assertRaisesRegex(FeatureShardError, "only NumPy NPY"):
            read_shard(self.shard)

    def test_oversized_header_is_rejected_with_a_small_bounded_file(self):
        header = b"{'descr': '<f4', 'fortran_order': False, 'shape': (1, 1), }"
        header = header + b" " * (12020 - len(header) - 1) + b"\n"
        payload = (
            b"\x93NUMPY\x02\x00" + struct.pack("<I", len(header)) + header + b"\0" * 4
        )
        self.assertLess(len(payload), 16384)
        self.replace_payload(payload, shape=[1, 1])
        with self.assertRaisesRegex(FeatureShardError, "invalid teacher feature shard"):
            read_shard(self.shard)

    def test_truncated_array_and_invalid_magic_are_rejected(self):
        valid = (self.shard / "features.npy").read_bytes()
        for payload in (valid[:-1], b"invalid-npy"):
            with self.subTest(payload_length=len(payload)):
                self.replace_payload(payload)
                with self.assertRaises(FeatureShardError):
                    read_shard(self.shard)

    def test_external_shape_and_decoded_bytes_are_both_bound(self):
        payload = (self.shard / "features.npy").read_bytes()
        self.replace_payload(payload, shape=[1, 8])
        with self.assertRaisesRegex(FeatureShardError, "noncanonical"):
            read_shard(self.shard)
        self.replace_payload(payload, shape=[2, 4], raw_digest="0" * 64)
        with self.assertRaisesRegex(FeatureShardError, "noncanonical"):
            read_shard(self.shard)


if __name__ == "__main__":
    unittest.main()
