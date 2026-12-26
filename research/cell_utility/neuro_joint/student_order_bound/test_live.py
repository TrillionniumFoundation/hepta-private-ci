from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import verify, solver


class LocalTools(unittest.TestCase):
    def test_permutations(self):
        report = json.loads((verify.HERE/"results.json").read_bytes())
        self.assertTrue(report["pristine"])
        n = report["trials_per_plan"]
        self.assertEqual(n, 512*24)
        for file, digest in report["sources"].items():
            self.assertEqual(sha256((verify.HERE/file).read_bytes()).hexdigest(), digest)
        self.assertEqual({tuple(x["plan"]) for x in report["rows"]}, set(solver.schedules(4,4)))
        total = 0
        for item in report["rows"]:
            stats = item["measured"]
            work, turns = solver.means(tuple(item["plan"]))
            self.assertEqual(stats["hits"], n)
            self.assertEqual(stats["maximum"], 4)
            self.assertEqual(stats["work"], work*n)
            self.assertEqual(stats["rounds"], turns*n)
            total += stats["work"]
        for name, stats in report["active"].items():
            total += stats["work"]
            self.assertEqual(stats["hits"], 0 if name == "pooled_raw" else n)
            if name != "pooled_raw":
                self.assertEqual(F(stats["work"], n), F(5,2))
        self.assertEqual(report["reads"], total)
