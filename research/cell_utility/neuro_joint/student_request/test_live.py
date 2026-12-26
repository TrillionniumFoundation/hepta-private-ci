from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import train, live


class Comparison(unittest.TestCase):
    def test_guard(self):
        equal = {"model": {m: dict(ci=[v,v]) for m,v in zip(live.METRICS, live.THRESHOLD, strict=True)}}
        self.assertFalse(live.gate(equal)["model"])
        equal["model"]["fewer_extra"]["ci"][0] = .01
        self.assertTrue(live.gate(equal)["model"])
        equal["model"]["recall_change"]["ci"][0] = -.02001
        self.assertFalse(live.gate(equal)["model"])

    def test_replay(self):
        x = json.loads((train.HERE/"results.json").read_bytes())
        self.assertEqual(x["gate"], live.gate(x["paired"]))
        self.assertTrue(x["disjoint"])
        for k, v in x["sources"].items():
            self.assertEqual(sha256((train.HERE/k).read_bytes()).hexdigest(), v)
        for group in [*x["panels"].values(), x["aggregate"]]:
            for k, row in group.items():
                self.assertEqual(row["extra"], group["base"]["extra"] + row["added"] - row["avoided"])
                self.assertEqual(row["net"], row["hit"] - row["extra"])
                self.assertLessEqual(row["hit"], row["nonempty"])
                self.assertLessEqual(row["hit"], row["triggered"])
        for k, obj in x["paired"].items():
            for m, stats in obj.items():
                self.assertEqual(stats["mean"], float(F(stats["exact"])))
                self.assertLessEqual(stats["positive"] + stats["negative"], 23)
                self.assertLessEqual(stats["ci"][0], stats["ci"][1])
