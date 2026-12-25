import json
import unittest
from .wire import HEADER,PREFIX,REQUEST
from .cluster import HERE


class RouteCost(unittest.TestCase):
    def test_traffic(self):
        source = json.loads((HERE/"peers/results.json").read_bytes())
        r = json.loads((HERE/"peers/wire_results.json").read_bytes())
        train = json.loads((HERE/"peers/clusters.json").read_bytes())["profile"]
        self.assertEqual(r["verified_tables"],24)
        f,v,z = r["codecs"]
        self.assertLess(z["total"],v["total"])
        self.assertLess(v["total"],f["total"])
        overhead = 2*PREFIX.size+REQUEST.size+HEADER.size
        self.assertEqual(f["wire"],[12*n+overhead for n in train["counts"][0]["transitions"]])
        for c in r["codecs"]:
            self.assertEqual(c["total"],sum(c["wire"]))
            self.assertEqual(c["request"]+c["response"],c["total"])
        for k,p in r["panels"].items():
            self.assertTrue(p["exact"])
            self.assertEqual(p["naive"],source["panels"][k]["remote"]["2"]["bytes"])
            self.assertEqual(p["cache"]["8"]["lru"]["bytes"],z["total"])
            self.assertEqual(p["cache"]["2"]["lru"],p["cache"]["2"]["min_misses"])
            self.assertGreater(p["cache"]["4"]["lru"]["misses"],p["cache"]["4"]["min_misses"]["misses"])
