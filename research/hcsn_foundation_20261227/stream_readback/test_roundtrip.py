"""Use PYTHONPATH=. and set HCSN_READBACK to the built Rust example."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from pack_checkpoint import pack, plan
from tools.hcsn.foundation_20261227.artifacts import TensorSpec, write_checkpoint


class PackedReadback(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.frames = root / "frames"
        self.packed = root / "packed"
        self.layout = root / "layout.txt"
        self.index = root / "index.bin"
        self.example = os.environ["HCSN_READBACK"]
        specs = [TensorSpec("a", (8, 12)), TensorSpec("b", (6,), owner=2, category="buffer"),
                 TensorSpec("c", (2, 2), owner=2), TensorSpec("d", (2,))]
        self.manifest = write_checkpoint(
            self.frames, specs, lambda _, i, n: np.arange(i, i+n, dtype="<f4"),
            max_chunk_bytes=256,
        )
        pin = sha256((self.frames / "manifest.json").read_bytes()).hexdigest()
        self.receipt = pack(self.frames, self.packed, pin, 1 << 14)
        self.layout.write_text("".join(
            " ".join(map(str, row)) + "\n" for row in self.receipt["lengths"]
        ))
        script = Path(__file__).with_name("export_index.py")
        info = json.loads(subprocess.check_output([
            sys.executable, "-B", str(script), str(self.packed), pin, str(self.index)
        ]))
        self.opts = [str(self.index), pin, info["index"], str(info["physical_bytes"])]

    def invoke(self, packed=True, valid=True):
        args = [self.example, str(self.packed if packed else self.frames), *self.opts]
        if packed:
            args.append(str(self.layout))
        result = subprocess.run(args, capture_output=True, timeout=10)
        if valid:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
        return result.stdout.split()

    def test_raw_and_packed_match(self):
        output = self.invoke()
        self.assertEqual(output, self.invoke(packed=False))
        self.assertEqual(list(map(int, output[3:])), [4, 6, 2, 1200, 102, 6, 99, 5])
        values = b"".join(np.arange(n, dtype="<f4").tobytes() for n in [96, 6, 4, 2])
        self.assertEqual(output[2], sha256(values).hexdigest().encode())

    def test_pack_boundaries(self):
        self.assertEqual(self.receipt["lengths"], [[256, 256, 256], [152, 144], [136]])
        self.assertEqual(self.receipt["model_files"], 4)
        with self.assertRaises(ValueError):
            plan(self.manifest, 17000)

    def test_destination_is_not_reused(self):
        with self.assertRaises(FileExistsError):
            pack(self.frames, self.packed, self.receipt["manifest"], 1 << 14)

    def test_requires_exact_layout(self):
        original = self.layout.read_text()
        self.layout.write_text(original.replace("152 144", "144 152"))
        self.invoke(valid=False)
        self.layout.write_text(original.rstrip().rsplit("\n", 1)[0])
        self.invoke(valid=False)

    def test_exact_member_set(self):
        (self.packed / "surplus").write_bytes(b"next version")
        self.invoke(valid=False)
        self.invoke(packed=False)

    def test_complete_last_pack(self):
        file = self.packed / "pack_00000002.bin"
        file.write_bytes(file.read_bytes()[:-4])
        self.invoke(valid=False)


if __name__ == "__main__":
    unittest.main()
