from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from .build import build
from .kernel import verify


class Native(unittest.TestCase):
    def test_compiled(self):
        with TemporaryDirectory() as d:
            _, calls, _, _ = build(Path(d))
            self.assertEqual(verify(calls), dict(per_backend=6305, bad_shapes=6, bad_pairs=59236))
