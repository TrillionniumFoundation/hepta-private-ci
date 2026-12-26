from hashlib import sha256
import json
from unittest import TestCase

from . import bench as b


class Recorded(TestCase):
    def test_full_inventory(self):
        v = json.loads((b.HERE/"results.json").read_bytes())
        self.assertEqual(v["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertTrue(v["empty"] and v["groups_exact"])
        self.assertEqual(v["accounts"],20)
        self.assertEqual(v["fold_sets"],212)
        fit = v["training"]
        self.assertEqual((fit["learned"],fit["turns"],fit["excluded_failures"],fit["unavailable"]),
                         (299,4420,73,144))
        self.assertEqual((fit["packets"],fit["bytes"]),(59,194877))
        self.assertEqual(v["initial"]["contacts"],20)
        w = v["withdrawal"]
        self.assertEqual(w.get("contacts",0)+w.get("reused",0),380)
        self.assertLessEqual(w.get("changed",0),w.get("contacts",0))
        for field in ("requests","replies"):
            self.assertLessEqual(w.get(field,0),w["all_"+field])
        for stats in v["controls"].values():
            self.assertEqual(stats["turns"],20*5420)
            self.assertLessEqual(stats.get("affects_actions",0),stats["different_fit"])
            self.assertLessEqual(stats.get("different_actions",0),stats.get("different_expert",0))
