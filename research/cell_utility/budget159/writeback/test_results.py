from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).parent


class CheckpointPanel(TestCase):
    def setUp(self):
        self.r = json.loads((ROOT/"results.json").read_bytes())

    def test_scope(self):
        for p,d in self.r["programs"].items():
            self.assertEqual(sha256((ROOT/p).read_bytes()).hexdigest(),d)
        self.assertEqual(self.r["seed_hex"],(ROOT/"seed.txt").read_text().strip())
        self.assertEqual(self.r["overlap"],dict(previous=656,common=0,unique=128))
        self.assertEqual(sum(self.r[k] for k in ("shared_edits","real_users","adoptions")),0)

    def test_acceptance(self):
        stats = self.r["stats"]
        for name,n in (("direct",16),("adam",15),("bias",12)):
            m = stats[name]
            self.assertEqual(m["accepted"],n)
            self.assertEqual(m["materialized"],n)
            self.assertEqual(m["fallback"]+n,m["proposals"])
            self.assertEqual(m["no_edit_needed"]+m["proposals"],128)
            self.assertTrue(n<=m["changed_words"]<=147*n)

    def test_quality(self):
        for x in self.r["panels"].values():
            self.assertTrue(all(x["gates"].values()))
            self.assertEqual(x["worlds_fewer_calls"]["direct"],14)
            self.assertGreater(x["direct_minus"]["e6"]["J"][0],0)
            self.assertLess(x["direct_minus"]["cut"]["J"][1],0)
            self.assertEqual(x["direct_minus"]["adam"]["J"],[0.,0.])
            for key in ("mean","calls","pooled_CVaR95","J"):
                self.assertEqual(x["point"]["direct"][key],x["point"]["adam"][key])
        self.assertTrue(self.r["passed"])
