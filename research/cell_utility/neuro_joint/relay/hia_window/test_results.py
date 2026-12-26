import json
from unittest import TestCase

from prefix import root
from .lock import HERE,PRIOR


class Report(TestCase):
    def test_identity(self):
        frozen = json.loads((HERE/"frozen.json").read_text())
        result = json.loads((HERE/"results.json").read_text())
        prior = json.loads((PRIOR/"results.json").read_text())
        timing = json.loads((HERE/"timing.json").read_text())["benchmark"]
        self.assertEqual(result["identity"],frozen["identity"])
        self.assertEqual(result["panels"],root(prior["panels"]))
        self.assertEqual(result["balances"],prior["gates"])
        self.assertEqual(result["tasks"],(17+38)*3*3*2*4)
        self.assertEqual(result["rows"],prior["calls"])
        self.assertEqual(result["input_bytes"],16*result["rows"])
        self.assertEqual(result["output_bytes"],24*result["rows"])
        self.assertEqual(result["budget_bytes"],8*result["tasks"])
        for k in ("tasks","rows"):
            self.assertEqual(result[k],timing[k])
        self.assertEqual(timing["passes"],5)
        batch = timing["arms"]["batch"]
        for name in ("scalar","host"):
            other = timing["arms"][name]
            self.assertEqual(other["batch_median_lower"],batch["p50"]<other["p50"])
            self.assertEqual(other["batch_total_lower"],batch["total_ns"]<other["total_ns"])
            self.assertLessEqual(other["paired_batch_wins"],timing["tasks"])
