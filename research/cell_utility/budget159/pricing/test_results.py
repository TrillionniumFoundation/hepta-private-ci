import json
from hashlib import sha256
import unittest
from .train import HERE, identities


class PricedReplay(unittest.TestCase):
    def test_lock(self):
        raw = (HERE/"sealed.json").read_bytes()
        fit = json.loads(raw)
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(sha256(raw).hexdigest(),result["lock_sha256"])
        self.assertEqual(fit["code"],identities())
        self.assertEqual((HERE/"seed.txt").read_text().strip(),result["seed_hex"])
        self.assertEqual(len(fit["deltas"]),65)
        self.assertEqual(len(fit["metrics"]),132)
        self.assertEqual(len(fit["monotonicity"]["violations"]),3)
        self.assertEqual(fit["train"]["checks"],160)
        self.assertEqual((result["unique"],result["overlap_prior"]),(64,0))
        self.assertFalse(result["primary_pass"])
        self.assertEqual(result["primary"],"e6")
        self.assertEqual(fit["selected"]["direct"],result["primary"])
        for key,law in result["laws"].items():
            chosen = law[fit["selected"]["direct_cut"]]["against"]["e6_cut"]
            self.assertFalse(chosen["passed"])
            self.assertFalse(chosen["gates"]["calls"])
            self.assertEqual(chosen["gates"]["mean"],key=="learned")
            self.assertTrue(law["e6_cut"]["against"]["e6"]["passed"])
            for selected in ("selected","unconstrained"):
                self.assertFalse(set(fit[selected].values())-set(law))
