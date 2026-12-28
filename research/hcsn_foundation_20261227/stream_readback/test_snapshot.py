"""Pinned local version and partial availability checks using the original writer."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from pack_checkpoint import pack
from snapshot import PackedSnapshot
from tools.hcsn.foundation_20261227.artifacts import TensorSpec, write_checkpoint


class PinnedAccess(unittest.TestCase):
    def setUp(self):
        parent = TemporaryDirectory()
        self.addCleanup(parent.cleanup)
        self.root = Path(parent.name)
        self.a = self.version(1)
        self.b = self.version(2)

    def version(self, version):
        source = self.root / f"frame{version}"
        destination = self.root / f"version{version}"
        specs = [TensorSpec("x", (3, 25)), TensorSpec("y", (8,), owner=1)]
        write_checkpoint(source, specs, lambda _, i, n: np.arange(i, i+n, dtype="<f4")+version,
                         max_chunk_bytes=256)
        pin = sha256((source / "manifest.json").read_bytes()).hexdigest()
        info = pack(source, destination, pin, 16384)
        layout = "".join(" ".join(map(str, row)) + "\n" for row in info["lengths"])
        return destination, pin, 16384, sha256(layout.encode()).hexdigest()

    def test_two_versions_remain_independent(self):
        snapshots = [PackedSnapshot(*self.a), PackedSnapshot(*self.b)]
        def task(i):
            data, receipt = snapshots[i].read_slice("x", 31, 35)
            self.assertEqual(receipt.frames, 3)
            self.assertEqual(receipt.manifest, (self.a, self.b)[i][1])
            return data.tolist()
        with ThreadPoolExecutor(3) as pool:
            indexes = [0, 1, 1, 0] * 6
            for i, data in zip(indexes, pool.map(task, indexes)):
                self.assertEqual(data, list(range(32+i, 67+i)))

    def test_only_requested_pack_is_required(self):
        (self.a[0] / "pack_00000001.bin").unlink()
        view = PackedSnapshot(*self.a)
        data, receipt = view.read_slice("x", 31, 2)
        self.assertEqual(data.tolist(), [32,33])
        self.assertEqual((receipt.frames, receipt.physical_bytes, receipt.returned_bytes), (2,512,8))
        with self.assertRaises(ValueError):
            view.read_slice("y", 0, 1)

    def test_request_must_match_manifest(self):
        with self.assertRaises(ValueError):
            PackedSnapshot(self.b[0], *self.a[1:])
        with self.assertRaises(ValueError):
            PackedSnapshot(*self.a[:3], "0"*64)

    def test_touched_bytes_are_checked(self):
        view = PackedSnapshot(*self.a)
        path = self.a[0] / "pack_00000000.bin"
        raw = bytearray(path.read_bytes())
        raw[-1] ^= 1
        path.write_bytes(raw)
        self.assertEqual(view.read_slice("x",0,1)[0].tolist(), [1])
        with self.assertRaises(ValueError):
            view.read_slice("x",60,10)

    def test_empty_and_past_end(self):
        view = PackedSnapshot(*self.b)
        values, receipt = view.read_slice("x", 75, 0)
        self.assertEqual((values.size,receipt.frames), (0,0))
        for args in [("x", 75, 1), ("x", -1, 0), ("other", 0, 3), ("y", 0, True)]:
            with self.assertRaises(ValueError):
                view.read_slice(*args)

    def test_owned_memory(self):
        view = PackedSnapshot(*self.a)
        array, receipt = view.read_slice("y", 0, 8)
        self.assertEqual(receipt.owner, 1)
        array.fill(0)
        self.assertEqual(view.read_slice("y",0,8)[0].tolist(),list(range(1,9)))


if __name__ == "__main__":
    unittest.main()
