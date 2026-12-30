from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from pack_checkpoint import pack
from tools.hcsn.foundation_20261227.artifacts import TensorSpec, write_checkpoint
from window_index import PackedSnapshot, WindowSnapshot, export_windows, WIDTH


class Windows(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(tmp.name) / "src"
        packed = Path(tmp.name) / "dst"
        specs = [TensorSpec("a", (17000,)), TensorSpec("b", (31,), owner=2)]
        write_checkpoint(source, specs, lambda _, i, n: np.arange(i, i+n, dtype="<f4"),
                         max_chunk_bytes=2*WIDTH+128)
        pin = sha256((source / "manifest.json").read_bytes()).hexdigest()
        rows = pack(source, packed, pin, WIDTH)["lengths"]
        layout = "".join(" ".join(map(str, row)) + "\n" for row in rows)
        self.args = (packed, pin, WIDTH, sha256(layout.encode()).hexdigest())
        self.base = PackedSnapshot(*self.args)
        self.catalog = export_windows(self.base)
        self.digest = sha256(self.catalog).hexdigest()
        self.view = WindowSnapshot(*self.args, self.catalog, self.digest)

    def test_windows_and_frames(self):
        for lo, n in [(0,0),(0,1),(4095,2),(8191,2),(0,17000),(16383,617),(16998,2)]:
            a, _ = self.base.read_slice("a",lo,n)
            b, receipt = self.view.read_slice("a",lo,n)
            self.assertEqual(a.tobytes(), b.tobytes())
            self.assertEqual(receipt.returned_bytes, 4*n)

    def test_final_window_is_short(self):
        _, x = self.view.read_slice("a",16999,1)
        self.assertEqual(x.physical_bytes, 616*4)
        _, y = self.view.read_slice("b",30,1)
        self.assertEqual(y.physical_bytes, 31*4)
        _, z = self.view.read_slice("a",4095,2)
        self.assertEqual(z.physical_bytes, 2*WIDTH)

    def test_catalog_bindings(self):
        other = self.catalog[:40]+bytes([self.catalog[40]^1])+self.catalog[41:]
        for data,pin in [(other,self.digest),(other,sha256(other).hexdigest()),
                         (self.catalog[:-1],self.digest),(self.catalog,"0"*64)]:
            with self.assertRaises(ValueError):
                WindowSnapshot(*self.args,data,pin)

    def test_catalog_allows_partial_storage(self):
        (self.args[0]/"pack_00000001.bin").unlink()
        snapshot = WindowSnapshot(*self.args,self.catalog,self.digest)
        self.assertEqual(snapshot.read_slice("a",1,1)[0].tolist(),[1])
        with self.assertRaises(ValueError):
            snapshot.read_slice("b",1,1)
        with self.assertRaises(ValueError):
            export_windows(self.base)

    def test_window_scope(self):
        path = self.args[0]/"pack_00000000.bin"
        with path.open("r+b") as f:
            f.seek(128+WIDTH)
            f.write(b"1234")
        self.assertEqual(self.view.read_slice("a",1,1)[0].tolist(),[1])
        with self.assertRaises(ValueError):
            self.view.read_slice("a",4096,1)
        with self.assertRaises(ValueError):
            self.base.read_slice("a",1,1)


if __name__ == "__main__":
    unittest.main()
