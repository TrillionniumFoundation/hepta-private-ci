"""Integrity tests for the independent local-session format; no model weights."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile

import numpy as np
from .session_state_v1 import save_snapshot, load_snapshot


def fixture_binding():
    profile = dict(python="fixture", numpy="fixture", torch="fixture",
                   device="cpu", device_name="fixture:cpu", dtype="float32",
                   scan_mode="sequential", matmul_precision="highest",
                   allow_tf32=False, mkldnn_enabled=True,
                   deterministic_algorithms=True, torch_num_threads=2,
                   torch_num_interop_threads=2)
    return dict(base_manifest_sha256="1"*64, consumer_source_sha256="2"*64,
                head_edit=None, encoder_id="numeric32-fixture-v1",
                preprocess_id="identity-box-v1", projection_id="full-hidden-v1",
                generation=7, session_id="local-session-v1",
                state_shape=[2, 1, 3], numerical_profile=profile)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root/"state.npz"
        self.binding = fixture_binding()
        self.b = np.full((2, 1, 3), .25, dtype=np.float32)
        self.ready = np.full((2, 1, 3), .75, dtype=np.float32)

    def save(self):
        return save_snapshot(self.path, self.b, self.ready,
                             next_event_index=3, binding=self.binding)

    def load(self, path=None, binding=None, position=3):
        return load_snapshot(path or self.path, expected_binding=binding or self.binding,
                             expected_next_event_index=position)

    def payload(self):
        with np.load(self.path, allow_pickle=False) as source:
            return {key: source[key].copy() for key in source.files}

    def write_bad(self, payload, name="bad.npz"):
        path = self.root/name
        with path.open("xb") as stream:
            np.savez(stream, **payload)
        return path

    def test_exact_roundtrip_and_no_overwrite(self):
        first = self.save()
        old = self.path.read_bytes()
        b, ready, receipt = self.load()
        self.assertEqual(first, receipt)
        self.assertTrue(np.array_equal(b, self.b))
        self.assertTrue(np.array_equal(ready, self.ready))
        self.assertFalse(np.shares_memory(b, self.b))
        with self.assertRaises(FileExistsError):
            self.save()
        self.assertEqual(old, self.path.read_bytes())
        self.assertEqual(list(self.root.glob(".session-*")), [])

    def test_save_rejects_dtype_shape_nonfinite_and_domain(self):
        cases = [self.b.astype(np.float64), self.b.astype(">f4"),
                 self.b.reshape(1, 2, 3), np.full_like(self.b, np.nan),
                 np.full_like(self.b, 1.0001), np.full_like(self.b, -.001)]
        for value in cases:
            with self.subTest(dtype=str(value.dtype), shape=value.shape):
                with self.assertRaises(ValueError):
                    save_snapshot(self.path, value, self.ready,
                                  next_event_index=3, binding=self.binding)
        self.assertFalse(self.path.exists())

    def test_all_identity_and_cursor_mismatches_rejected(self):
        self.save()
        for key in ("base_manifest_sha256", "consumer_source_sha256", "encoder_id",
                    "preprocess_id", "projection_id", "session_id", "generation",
                    "state_shape", "head_edit", "numerical_profile"):
            changed = copy.deepcopy(self.binding)
            if key.endswith("sha256"):
                changed[key] = "a"*64
            elif key == "generation":
                changed[key] += 1
            elif key == "state_shape":
                changed[key] = [2, 1, 4]
            elif key == "head_edit":
                changed[key] = dict(manifest_sha256="3"*64, arrays_sha256="4"*64)
            elif key == "numerical_profile":
                changed[key]["torch_num_threads"] = 4
            else:
                changed[key] += ".changed"
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.load(binding=changed)
        with self.assertRaises(ValueError):
            self.load(position=4)

    def test_binding_unknown_fields_and_boolean_generation_rejected(self):
        for change in ({"extra": 1}, {"generation": True}):
            binding = dict(self.binding, **change)
            with self.assertRaises(ValueError):
                save_snapshot(self.path, self.b, self.ready,
                              next_event_index=3, binding=binding)
        with self.assertRaises(ValueError):
            save_snapshot(self.path, self.b, self.ready,
                          next_event_index=True, binding=self.binding)

    def test_load_rejects_altered_payload_and_bad_dtype(self):
        self.save()
        for index, value in enumerate((self.b + .1, self.b.astype(np.float64),
                                       np.full_like(self.b, np.inf),
                                       np.full_like(self.b, 1.1))):
            payload = self.payload()
            payload["b"] = value
            path = self.write_bad(payload, "bad"+str(index)+".npz")
            with self.assertRaises(ValueError):
                self.load(path)

    def test_unknown_and_duplicate_archive_members_rejected(self):
        self.save()
        payload = self.payload()
        payload["../outside"] = np.zeros(1, dtype=np.float32)
        with self.assertRaises(ValueError):
            self.load(self.write_bad(payload))
        duplicate = self.root/"duplicate.npz"
        duplicate.write_bytes(self.path.read_bytes())
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(duplicate, "a") as archive:
                archive.writestr("b.npy", b"duplicate")
        with self.assertRaises(ValueError):
            self.load(duplicate)

    def test_duplicate_or_unknown_metadata_fields_rejected(self):
        self.save()
        for index, prefix in enumerate(('{"schema":"duplicated",', '{"unknown":1,')):
            payload = self.payload()
            text = payload["metadata"].tobytes().decode("utf-8")
            text = prefix + text[1:]
            payload["metadata"] = np.frombuffer(text.encode("utf-8"), dtype=np.uint8)
            with self.assertRaises(ValueError):
                self.load(self.write_bad(payload, "metadata"+str(index)+".npz"))

    def test_load_rejects_symlink(self):
        self.save()
        link = self.root/"linked.npz"
        link.symlink_to(self.path)
        with self.assertRaises(OSError):
            self.load(link)


if __name__ == "__main__":
    unittest.main()

