from hashlib import sha256
import json
from unittest import TestCase

from . import bench as b


class Results(TestCase):
    def test_costs(self):
        result = json.loads((b.HERE/"results.json").read_bytes())
        prior = json.loads((b.prior.HERE/"results.json").read_bytes())
        self.assertEqual(result["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertEqual((result["verified"],result["row_bytes"],result["prior_binary_width"]),(4420,9,34))
        self.assertEqual(result["recalibration"],prior["recalibration"])
        self.assertTrue(result["matching"] and result["cleared"])
        for row,ref in zip(result["versions"],prior["versions"],strict=True):
            for k in ("epoch","active","operation","contacts","turns"):
                self.assertEqual(row[k],ref[k])
        costs = json.loads((b.HERE/"runtime.json").read_bytes())
        self.assertEqual(set(costs["traced_bytes"]),set(result["storage"]))
        self.assertEqual(result["versions"][-1]["compressed"],0)
        for group in costs["times"].values():
            for field in group.values():
                self.assertEqual(field["median"],sorted(field["rounds"])[1])
