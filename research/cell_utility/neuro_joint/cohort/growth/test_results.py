"""Rebuild decisions and sensitivity statistics from aggregate output only."""
import json
import unittest

import numpy as np

from .fit import cost, program
from .model import ARMS, NODES, PRIMARY
from .panels import ACTS, BLOCK, HERE, ORDERS, SEED, SPLITS, SUPPORT
from .scoring import DRAWS, Q


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fitted = json.loads((HERE/"training.json").read_text())
        cls.scored = json.loads((HERE/"results.json").read_text())

    def test_fit(self):
        self.assertEqual(program(), self.fitted["program"])
        self.assertEqual(self.fitted["archive"], self.scored["archive"])
        self.assertEqual(self.fitted["arms"], list(ARMS))
        self.assertLess(self.fitted["regroup_error"], 1e-9)
        meta = self.fitted["prepared"]
        self.assertEqual(meta["train"]["role_sizes"], [26]*3)
        for s in SPLITS:
            t = meta["panels"][s]
            e = self.scored["panels"][s]
            self.assertEqual(t["omitted"]+t["clients"]*SUPPORT+t["held"], t["raw"])
            self.assertEqual(sum(t["counts"]), e["dialogues"])
            self.assertEqual(e["groups"]["new_domain"]["sources"], sum(t["novel_domain"]))
            self.assertTrue(all(0 <= n <= e["steps"] for n in e["positives"]))
            self.assertTrue(0 <= e["includes_known"] <= e["dialogues"])

    def test_movements(self):
        for split in SPLITS:
            n = self.fitted["prepared"]["panels"][split]["clients"]
            d = self.fitted["diagnostics"][split]
            a = d["actions"]
            self.assertEqual(d["trials"], n*ORDERS)
            self.assertEqual(d["decisions"], n*ORDERS*SUPPORT//BLOCK)
            self.assertEqual(sum(d["final_depth"]), d["trials"])
            self.assertEqual(a["degree"][-1], np.arange(4)@d["final_depth"])
            np.testing.assert_equal(np.diff([0]+a["degree"]), np.subtract(a["grow"], a["prune"]))
            np.testing.assert_equal(np.sum([a[k] for k in ("grow", "prune", "stay")], axis=0),
                                    np.full(SUPPORT//BLOCK, d["trials"]))
            self.assertTrue(0 <= d["permutable"] <= 1 and 0 <= d["same_endpoint"] <= 1)
            self.assertEqual(len(set(v[0] for v in d["support"].values())), 1)

    def test_output_average(self):
        for s in SPLITS:
            p = self.scored["panels"][s]
            groups = p["groups"].values()
            n = sum(g["sources"] for g in groups)
            for k, b in p["brier"].items():
                self.assertAlmostEqual(b["main"], np.mean([b[j] for j in ACTS]))
                self.assertTrue(all(0 <= v <= 1 for v in b.values()))
                for j, v in b.items():
                    self.assertAlmostEqual(v, sum(g["brier"][k][j]*g["sources"] for g in groups)/n)

    def test_gate(self):
        self.assertEqual(self.scored["draws"], DRAWS)
        self.assertAlmostEqual(self.scored["q"], .05/12)
        for si, s in enumerate(SPLITS):
            panel = self.scored["panels"][s]
            n = self.fitted["prepared"]["panels"][s]["clients"]
            counts = np.random.default_rng([SEED, 2, si]).multinomial(n, np.full(n, 1./n), DRAWS)
            self.assertEqual(set(panel["comparisons"]), set(PRIMARY))
            for k, c in panel["comparisons"].items():
                diff = np.array(c["sources"])
                gain = panel["brier"][k]["main"]-panel["brier"]["growth"]["main"]
                self.assertAlmostEqual(gain, diff.mean())
                self.assertAlmostEqual(gain, c["gain"])
                self.assertAlmostEqual(gain, np.mean(panel["by_order"][k]))
                self.assertAlmostEqual(min(diff), c["worst"])
                lower = np.quantile(counts@diff/n, Q)
                self.assertAlmostEqual(lower, c["lower"])
                self.assertEqual(c["wins"], (diff > 0).sum())
                self.assertEqual(c["passed"], gain >= .001 and c["wins"] > n/2 and lower > 0)

    def test_accounting(self):
        people = sum(self.fitted["prepared"]["panels"][s]["clients"] for s in SPLITS)
        for q in (4, 5):
            v = self.fitted["cost"][str(q)]
            self.assertEqual(v, cost(q, people))
            self.assertEqual(v["central"], v["bank_down"]+v["profile"]+v["train_upload"])
            self.assertEqual(v["distributed"], v["central"]+v["group_extra"]+v["collect"]+v["descend"])
            self.assertEqual(v["bank_down"], NODES*v["root_down"])
