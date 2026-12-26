from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import train, live


class Value(unittest.TestCase):
    def test_masks_and_accounting(self):
        report = json.loads((train.HERE/"results.json").read_bytes())
        values = {int(k): F(v["exact"]) for k, v in report["metrics"].items()}
        prior = json.loads((train.before.HERE/"results.json").read_bytes())["results"]["normal"]
        self.assertEqual(report["metrics"]["0"], prior["ambiguous_fit"]["metrics"])
        self.assertEqual(report["metrics"]["3"], prior["learned"]["metrics"])
        for name, stamp in report["sources"].items():
            self.assertEqual(sha256((train.HERE/name).read_bytes()).hexdigest(), stamp)
        self.assertTrue(report["pristine"])
        for item in report["metrics"].values():
            self.assertEqual(item["n"], 2048)
            self.assertEqual(item["unauthorized"], 0)
            self.assertLessEqual(F(item["worst_seen"]), F(1, 50))
        observed = report["decomposition"]
        for k, v in live.allocate(values).items():
            self.assertEqual(observed[k], v)
        for k, raw in observed["exact"].items():
            self.assertAlmostEqual(float(F(raw)), observed["paired"][k]["mean"])

    def test_nonmonotone_examples(self):
        # Complementarity can be negative. Assignment must still obey efficiency.
        result = live.allocate({0: F(0), 1: F(1), 2: F(2), 3: F(2)})
        self.assertEqual(F(result["exact"]["interaction"]), F(-1))
        self.assertEqual(F(result["exact"]["shapley_identity"]), F(1, 2))
        self.assertEqual(F(result["exact"]["shapley_address"]), F(3, 2))
        few, many = result["aliases"][0], result["aliases"][-1]
        self.assertGreater(F(many["identity_only_total"]), F(few["identity_only_total"]))
