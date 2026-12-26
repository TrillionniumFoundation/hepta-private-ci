from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live


class Holdout(unittest.TestCase):
    def test_baseline_and_billing(self):
        folder = live.t.HERE
        r = json.loads((folder/"results.json").read_bytes())
        old = json.loads((live.l.prior.HERE/"results.json").read_bytes())
        self.assertEqual(r["accounts"],23)
        for k,h in r["sources"].items():
            self.assertEqual(sha256((folder/k).read_bytes()).hexdigest(),h)
        for arm in ("own","pooled"):
            self.assertEqual(r["final"]["all/"+arm]["exact"],old["overall"]["scores"][arm]["exact"])
        base = r["final"][r["main"]]
        for key,profile in r["final"].items():
            self.assertEqual(profile["n"],5420)
            self.assertEqual(profile["net"],profile["hit"]-profile["extra"])
            self.assertEqual(profile["missing"]+profile["proposed"]-profile["extra"],974)
            self.assertEqual(F(base["exact"])-F(profile["exact"]),F(r["comparison"][key]["exact"]))
            self.assertEqual(profile["mean"],r["paths"][key]["net"][-1])

    def test_timing(self):
        r = json.loads((live.t.HERE/"results.json").read_bytes())
        for arm in live.v.ROUTES:
            self.assertEqual(r["paths"]["partial/"+arm],r["paths"]["duplicates/"+arm])
            self.assertEqual(r["paths"]["partial/"+arm]["net"],r["paths"]["delayed/"+arm]["net"][3:])
        self.assertGreater(r["paths"][r["main"]]["falls"],0)
