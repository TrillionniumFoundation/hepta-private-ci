from hashlib import sha256
import json
import unittest

from . import live as l


class Evaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((l.t.HERE/"results.json").read_bytes())

    def test_billing(self):
        steps = self.record["steps"]
        self.assertEqual(steps["after"]+steps["through_first"],5420)
        for key,values in self.record["results"].items():
            self.assertAlmostEqual(values["net"],values["hit"]-values["extra"])
            self.assertAlmostEqual(values["missing"]+values["proposed"]-values["extra"],974)
            self.assertAlmostEqual(values["net"],sum(p["net"] for p in values["parts"].values()))
            self.assertAlmostEqual(values["paired"]["delta"],
                                   self.record["results"]["anonymous"]["mean"]-values["mean"])
        for k,h in self.record["files"].items():
            self.assertEqual(h,sha256((l.t.HERE/k).read_bytes()).hexdigest())

    def test_bounds(self):
        for name,a in self.record["bounds"].items():
            self.assertLessEqual(a["regret"],a["bound"]+1e-8)
            self.assertLessEqual(a["bound"],a["hoeffding"]+1e-8)
            self.assertEqual(a["steps"],5420)
            self.assertAlmostEqual(a["oracle"]-a["expected"],a["regret"])
        oracle = self.record["limits"]
        self.assertGreaterEqual(oracle["per_turn"],oracle["same_observation"])
        self.assertLessEqual(self.record["results"]["anonymous"]["net"],oracle["same_observation"]+1e-8)
