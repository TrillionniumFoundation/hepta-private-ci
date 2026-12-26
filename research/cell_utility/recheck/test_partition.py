import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .partition import verify
from .split import batches,discover


class Partition(unittest.TestCase):
    def test_discover(self):
        with patch("unittest.TestLoader.discover",return_value=unittest.TestSuite([self])):
            groups = discover()
        self.assertEqual(list(groups.values()),[[str(self)]])
        self.assertEqual(len(list(batches({"x":[1,2],"z":[3]},2))),2)

    def test_matching(self):
        with TemporaryDirectory() as d:
            out = Path(d)
            name = "test_t (a.b.C.test_t)"
            (out/"index.json").write_text(json.dumps([{"a.b":[name]}]))
            log = out/"0.log"
            log.write_text(name+" ... ok\nRan 1 tests in 0.001s\nOK\n")
            self.assertEqual(verify(out,[log]*4)["original_count"],1)
            (out/"index.json").write_text(json.dumps([{"a.b":[name,name]}]))
            with self.assertRaises(ValueError):
                verify(out,[log]*4)
