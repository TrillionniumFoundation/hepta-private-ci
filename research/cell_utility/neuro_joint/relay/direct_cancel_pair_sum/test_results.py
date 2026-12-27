from .run import HERE,lock
from unittest import TestCase
import json


class Test(TestCase):
    def test_delivery(self):
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(r["source"],lock())
        self.assertEqual(r["stats"]["joint"]["wire"],828)
        self.assertEqual(r["stats"]["joint"]["peak"],230)
        self.assertEqual(r["stats"]["separate"]["wire"]-r["stats"]["joint"]["wire"],184)
        self.assertTrue(all(0<=n<65536 for n in r["max_count"].values()))
        self.assertEqual(set(r["outputs"]),{"full","0","1"})