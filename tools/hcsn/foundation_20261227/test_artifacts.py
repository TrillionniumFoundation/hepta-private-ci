"""Artifact tests use real files, corruption cases and bounded construction."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np

import artifacts
from artifacts import ArtifactError, CheckpointReader, TensorSpec


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.specs = [TensorSpec("PERC_field", (3, 4, 14), owner=0),
                      TensorSpec("kernel.constants", (8,), owner=7,
                                 category="buffer", assignment="structural")]

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def fill(spec, start, count):
        return (np.arange(start, start + count, dtype=np.float32) - 3).astype("<f4")

    def checkpoint(self, name="model", **kwargs):
        directory = self.root / name
        manifest = artifacts.write_checkpoint(directory, self.specs, self.fill,
                                               max_chunk_bytes=256, **kwargs)
        return directory, manifest

    @staticmethod
    def save_manifest(directory, manifest):
        (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_real_counts_and_exact_cross_chunk_read(self):
        directory, manifest = self.checkpoint()
        self.assertEqual(manifest["counts"]["parameter_scalars"], 168)
        self.assertEqual(manifest["counts"]["buffer_scalars"], 8)
        self.assertEqual(manifest["counts"]["materialized_scalars"], 176)
        self.assertEqual(manifest["counts"]["nonzero_parameter_scalars"], 167)
        self.assertEqual(manifest["counts"]["nonzero_buffer_scalars"], 7)
        self.assertEqual(manifest["counts"]["physical_bytes"], sum(
            p.stat().st_size for p in directory.glob("*.npy")))
        self.assertTrue(all(p.stat().st_size <= 256 for p in directory.glob("*.npy")))
        with CheckpointReader(directory, cache_chunks=1) as reader:
            np.testing.assert_array_equal(reader.read_slice("PERC_field", 29, 106),
                                          np.arange(29, 135, dtype=np.float32) - 3)
            np.testing.assert_array_equal(reader.read_slice("kernel.constants", 0, 8),
                                          np.arange(8, dtype=np.float32) - 3)
            self.assertLessEqual(len(reader._cache), 1)
            self.assertEqual(reader.read_slice("PERC_field", 168, 0).size, 0)
        with self.assertRaises(ArtifactError):
            reader.read_slice("PERC_field", 0, 1)

    def test_deterministic_checkpoint_bytes(self):
        first, manifest = self.checkpoint("a", metadata={"method": "analytic", "independent_dof": 7})
        second, other = self.checkpoint("b", metadata={"method": "analytic", "independent_dof": 7})
        self.assertEqual(manifest, other)
        for member in first.iterdir():
            self.assertEqual(member.read_bytes(), (second / member.name).read_bytes())
        self.assertNotIn("learned_scalars", manifest["counts"])
        self.assertNotIn("active_scalars", manifest["counts"])

    def test_no_rehash_per_forward_slice(self):
        directory, _ = self.checkpoint()
        with CheckpointReader(directory) as reader:
            with mock.patch.object(artifacts, "verify_checkpoint", side_effect=AssertionError("rehash")):
                for start in [1, 32, 50, 100]:
                    self.assertEqual(float(reader.read_slice("PERC_field", start, 1)[0]), start - 3)

    def test_reader_rejects_changed_file(self):
        directory, manifest = self.checkpoint()
        with CheckpointReader(directory) as reader:
            reader.read_slice("PERC_field", 0, 1)
            path = directory / manifest["tensors"][0]["chunks"][0]["file"]
            with path.open("r+b") as handle:
                handle.seek(-4, 2)
                handle.write(np.array([99], dtype="<f4").tobytes())
            with self.assertRaises(ArtifactError):
                reader.read_slice("PERC_field", 0, 1)

    def test_missing_and_extra_files(self):
        directory, manifest = self.checkpoint()
        extra = directory / "not-a-parameter.npy"
        extra.write_bytes(b"x")
        with self.assertRaises(ArtifactError):
            artifacts.verify_checkpoint(directory)
        extra.unlink()
        (directory / manifest["tensors"][0]["chunks"][0]["file"]).unlink()
        with self.assertRaises(ArtifactError):
            artifacts.verify_checkpoint(directory)

    def test_duplicate_overlap_gap_and_traversal_rejected(self):
        _, original = self.checkpoint()
        mutations = [
            lambda m: m["tensors"][0]["chunks"][1].update(offset=0),
            lambda m: m["tensors"][0]["chunks"][1].update(offset=33),
            lambda m: m["tensors"][0]["chunks"][1].update(file="chunk_00000000.npy"),
            lambda m: m["tensors"][0]["chunks"][0].update(file="../chunk_00000000.npy"),
            lambda m: m["tensors"][0]["chunks"][0].update(file="/tmp/weights.npy"),
            lambda m: m["tensors"][0]["chunks"].pop(),
            lambda m: m["tensors"][1].update(name="PERC_field"),
            lambda m: m["counts"].update(parameter_scalars=1_000_000_000),
            lambda m: m["tensors"][0].update(shape=[1_000_000_000]),
            lambda m: m["tensors"][0].update(owner=True),
            lambda m: m["tensors"][0].update(numel=True),
            lambda m: m["tensors"][0].update(shape=[True, 168]),
            lambda m: m["counts"].update(chunks=True),
            lambda m: m["tensors"][0].update(category=[]),
        ]
        for change in mutations:
            candidate = copy.deepcopy(original)
            change(candidate)
            with self.subTest(change=change), self.assertRaises(ArtifactError):
                artifacts.validate_manifest(candidate)

    def test_corruption_and_trailing_bytes(self):
        directory, manifest = self.checkpoint()
        chunk = manifest["tensors"][0]["chunks"][0]
        path = directory / chunk["file"]
        original = path.read_bytes()
        changed = bytearray(original)
        changed[-1] ^= 1
        path.write_bytes(changed)
        with self.assertRaises(ArtifactError):
            artifacts.verify_checkpoint(directory)
        path.write_bytes(original + b"tail")
        chunk["file_bytes"] += 4
        chunk["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest["counts"]["physical_bytes"] += 4
        self.save_manifest(directory, manifest)
        with self.assertRaises(ArtifactError):
            artifacts.verify_checkpoint(directory)

    def test_nonfinite_or_wrong_dtype_cannot_be_blessed_by_hash(self):
        for case in ["nan", "int32", "float64", "wrong_shape"]:
            with self.subTest(case=case):
                directory, manifest = self.checkpoint(case)
                chunk = manifest["tensors"][0]["chunks"][0]
                path = directory / chunk["file"]
                values = np.load(path, allow_pickle=False)
                if case == "nan":
                    values[0] = np.nan
                elif case == "int32":
                    values = values.astype(np.int32)
                elif case == "float64":
                    values = values.astype(np.float64)
                else:
                    values = values.reshape(4, 8)
                np.save(path, values, allow_pickle=False)
                old_size = chunk["file_bytes"]
                chunk.update(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                             file_bytes=path.stat().st_size)
                manifest["counts"]["physical_bytes"] += chunk["file_bytes"] - old_size
                self.save_manifest(directory, manifest)
                with self.assertRaises(ArtifactError):
                    artifacts.verify_checkpoint(directory)

    def test_json_duplicate_nonfinite_and_unknown_fields(self):
        directory, manifest = self.checkpoint()
        path = directory / "manifest.json"
        for text in ["{\"schema\":1,\"schema\":2}", "{\"x\":NaN}", "{\"x\":Infinity}"]:
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ArtifactError):
                artifacts.read_manifest(directory)
        manifest["padding_scalars"] = 100
        self.save_manifest(directory, manifest)
        with self.assertRaises(ArtifactError):
            artifacts.read_manifest(directory)

    def test_symlink_rejected(self):
        directory, manifest = self.checkpoint()
        chunk = directory / manifest["tensors"][0]["chunks"][0]["file"]
        target = self.root / "external.npy"
        chunk.rename(target)
        chunk.symlink_to(target)
        with self.assertRaises(ArtifactError):
            artifacts.verify_checkpoint(directory)

    def test_invalid_filler_is_atomic_and_never_padding(self):
        for name, fill in [
            ("short", lambda s, a, n: np.zeros(n - 1, dtype="<f4")),
            ("wrong_dtype", lambda s, a, n: np.zeros(n, dtype="<f8")),
            ("notfinite", lambda s, a, n: np.full(n, np.inf, dtype="<f4")),
        ]:
            with self.subTest(name=name), self.assertRaises(ArtifactError):
                artifacts.write_checkpoint(self.root / name, self.specs, fill, max_chunk_bytes=256)
            self.assertFalse((self.root / name).exists())
            self.assertFalse(list(self.root.glob(f".{name}.building-*")))

    def test_billion_spec_requests_only_one_bounded_chunk(self):
        calls = []

        def stop(spec, start, count):
            calls.append((spec.numel, start, count))
            raise RuntimeError("intentional bounded-generation probe; no billion file constructed")

        with self.assertRaisesRegex(RuntimeError, "intentional"):
            artifacts.write_checkpoint(self.root / "large", [TensorSpec("PERC_field", (1_000_000_000,))], stop)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:2], (1_000_000_000, 0))
        self.assertLess(calls[0][2] * 4, 64 << 20)
        self.assertFalse((self.root / "large").exists())

    def test_destination_and_bad_slice_protection(self):
        directory, _ = self.checkpoint()
        with self.assertRaises(ArtifactError):
            artifacts.write_checkpoint(directory, self.specs, self.fill)
        with CheckpointReader(directory, max_slice_scalars=10) as reader:
            for start, count in [(-1, 1), (0, -1), (167, 2), (0, 11), (True, 1)]:
                with self.subTest(start=start, count=count), self.assertRaises(ArtifactError):
                    reader.read_slice("PERC_field", start, count)
        for cap in [True, 255, (64 << 20) + 1]:
            with self.subTest(cap=cap), self.assertRaises(ArtifactError):
                artifacts.write_checkpoint(self.root / "badcap", self.specs, self.fill, max_chunk_bytes=cap)


if __name__ == "__main__":
    unittest.main()
