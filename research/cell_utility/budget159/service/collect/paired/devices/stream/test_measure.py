import json
from unittest import TestCase
from .measure import HERE,replay


class Saved(TestCase):
    def test_rebuild(self):
        r=replay()
        self.assertEqual(r,json.loads((HERE/"compact.json").read_bytes()))
        self.assertEqual(r["sizes"],[[50,104,182,244,222]]*5)
        self.assertEqual(r["slots"],1025)
        self.assertEqual(r["io"],8020)
        self.assertEqual(r["wire"]+r["extra"],4220)
        self.assertEqual(r["io"]+r["wire"]+r["extra"],12240)
