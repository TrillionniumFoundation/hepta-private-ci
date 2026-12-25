import json
import os
from pathlib import Path
import tempfile
import unittest

from evaluate import MAX
from paid import gate, predict, provide


class TestRead(unittest.TestCase):
    def test_bytes(self):
        api = gate(Path(os.environ["READ_LIBRARY"]))
        for group in range(4, 32):
            for mask in (0, 2**32-1, 1 << group, 2**32-1-(1 << group)):
                for width in (1, 64):
                    for left in (0, width-1, width, 131072):
                        want = width if (mask >> group) & 1 else 0
                        self.assertEqual(api(mask, group, width, left), MAX if left < want else want)
        for args in ((0, 3, 1, 1), (1, 32, 8, 0), (2**32, 4, 1, 1),
                     (0, 5, 0, 5), (0, 6, 65, 1), (0, 6, 2, 131073)):
            self.assertEqual(api(*args), MAX)

    def test_delivery(self):
        with tempfile.TemporaryDirectory() as root:
            src, req, dst = [Path(root)/k for k in ("src", "req", "dst")]
            src.write_bytes(b"aaBBccDD")
            row = ["q", 0, 0, 2, [0]*4, [1, 3]]
            req.write_text(json.dumps([row]))
            provide(src, req, dst)
            self.assertEqual(dst.read_bytes(), b"BBDD")
            with self.assertRaises(FileExistsError):
                provide(src, req, dst)
            src.write_bytes(b"aaBBccD")
            failed = dst.with_suffix(".short")
            with self.assertRaisesRegex(ValueError, "short delivery"):
                provide(src, req, failed)
            with self.assertRaises(FileExistsError):
                provide(src, req, failed)
            row[-1] = [0, 0]
            req.write_text(json.dumps([row]))
            with self.assertRaisesRegex(ValueError, "selection"):
                provide(src, req, dst.with_suffix(".dup"))

    def test_excess_response(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            np.savez(base/"dummy.npz", z=[0])
            (base/"requests").write_text("[]")
            (base/"response").write_bytes(b"unpaid")
            with self.assertRaisesRegex(ValueError, "trailing"):
                predict(base/"dummy.npz", base/"requests", base/"response", base/"unused")
