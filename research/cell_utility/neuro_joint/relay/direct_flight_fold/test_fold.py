from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
from .build import build
from .core import DENOM,verify,edges,paired,pack,OFFSET


class Fold(TestCase):
    def test_synthetic(self):
        with TemporaryDirectory() as tmp:
            _,calls,_,_ = build(Path(tmp))
            self.assertEqual(verify(calls)["valid"],275)

    def test_range(self):
        for v in (-OFFSET-1,OFFSET):
            with self.assertRaises(ValueError):
                pack([v]*256)
        for j in range(8):
            records = [-OFFSET if m>>j&1 else OFFSET-1 for m in range(256)]
            expected = tuple(-DENOM*(2*OFFSET-1) if j==i else 0 for i in range(8))
            self.assertEqual(paired(records),expected)
            self.assertEqual(edges(records),expected)
