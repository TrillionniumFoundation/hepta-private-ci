from unittest import TestCase
from .verify import json,HERE,verify


class ByteReplay(TestCase):
    def test_all(self):
        x=verify()
        self.assertEqual(x,json.loads((HERE/"report.json").read_bytes()))
        self.assertEqual(x["current_bytes"]+x["saved"],x["old_bytes"])
        self.assertEqual([x["current_bytes"],x["binary_bytes"],x["checkpoint_io"]],[3890,2865,77074])
        self.assertEqual(sum(r["read"] for r in x["rounds"]),38537)
