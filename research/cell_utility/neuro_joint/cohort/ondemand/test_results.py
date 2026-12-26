"""Reconstruct the byte identities, margins and bootstrap gates from the public counters."""
import json
import unittest

import numpy as np

from .acquire import BUDGETS, MAIN, POLICIES
from .fit import FAULTS, HERE, MODES, TESTED, program
from .scoring import DRAWS, PAIRS, Q, SEED, SPLITS
from .wire import BASE, GUIDE_SIZE, MODEL_SIZE, REPLY, REQUEST, limit


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fit = json.loads((HERE/"training.json").read_text())
        cls.score = json.loads((HERE/"results.json").read_text())

    def test_lock(self):
        self.assertEqual(self.fit["program"], program())
        self.assertEqual(self.fit["archive"], self.score["archive"])
        self.assertEqual(self.fit["limits"], [limit(k) for k in BUDGETS])
        for p in self.score["panels"].values():
            self.assertLess(p["previous_error"], 1e-12)
            for row in p["curves"].values():
                self.assertAlmostEqual(row[0]["brier"], p["root"])

    def test_cold(self):
        for s, p in self.fit["panels"].items():
            n = p["clients"]*p["orders"]
            for m in POLICIES:
                for i, k in enumerate(BUDGETS):
                    c = p["curves"][str(k)][m]
                    b = self.score["panels"][s]["curves"][m][i]
                    self.assertEqual(sum(c["model_counts"]), n)
                    qty = sum((j+1)*v for j, v in enumerate(c["model_counts"]))
                    guide = int(k > 1 and m != "global")
                    total = n*(BASE + guide*(GUIDE_SIZE+BASE)) + qty*(MODEL_SIZE+BASE)
                    self.assertEqual(total, c["traffic"]["cold"]["edge"])
                    self.assertEqual(n*(1+guide)+qty, c["traffic"]["cold"]["requests"])
                    self.assertAlmostEqual(total/n, c["bytes"])
                    self.assertAlmostEqual(limit(k)-total/n, c["unused"])
                    self.assertLessEqual(c["max_bytes"], limit(k))
                    self.assertEqual(c["bytes"], b["bytes"])
                    if m in TESTED:
                        self.assertEqual(c["at_cap"], n)
                    if m == "global":
                        self.assertEqual(b["bytes"], limit(1))

    def test_cache(self):
        for s, p in self.fit["panels"].items():
            n = p["clients"]*p["orders"]
            for row in p["curves"].values():
                for c in row.values():
                    for state in MODES:
                        v = c["traffic"][state]
                        self.assertEqual(v["root"]+v["edge"], v["total"])
                        self.assertEqual(v["uplink"]+v["downlink"], v["edge"])
                        self.assertEqual(v["uplink"], v["requests"]*REQUEST.size)
                        self.assertGreaterEqual(v["root"], n*BASE)
                        self.assertLessEqual(v["root"], v["edge"])
                        if state == "same":
                            self.assertEqual(v["edge"], n*BASE)
                        if state == "rotate":
                            self.assertLessEqual(v["edge"], c["traffic"]["cold"]["edge"])
                            self.assertEqual((v["edge"]-n*BASE) % (MODEL_SIZE+BASE), 0)

    def test_increment(self):
        for p in self.score["panels"].values():
            for rows in p["curves"].values():
                for i, b in enumerate(rows):
                    self.assertAlmostEqual(p["root"]-b["brier"], b["gain"])
                    if b["gain_per_byte"] is not None:
                        self.assertAlmostEqual(b["gain_per_byte"]*(b["bytes"]-limit(1)), b["gain"])
                    if i:
                        self.assertAlmostEqual(rows[i-1]["brier"]-b["brier"], b["additional_gain"])
                        self.assertAlmostEqual(b["bytes"]-rows[i-1]["bytes"], b["more_bytes"])
                        if b["additional_per_byte"] is not None:
                            self.assertAlmostEqual(b["additional_per_byte"]*b["more_bytes"], b["additional_gain"])

    def test_failure(self):
        for s, p in self.score["panels"].items():
            for k in TESTED:
                totals = self.fit["panels"][s]["faults"][k]
                expected = (limit(MAIN)-MODEL_SIZE//2, 2*BASE+MODEL_SIZE//2,
                            REQUEST.size+REPLY.size//2)
                for key, size in zip(FAULTS, expected, strict=True):
                    self.assertEqual(totals[key]["bytes_mean"], size)
                self.assertAlmostEqual(p["faults"][k]["root"]["brier"], p["local"])
                self.assertEqual(p["faults"][k]["version"]["deterioration"], 0)
                self.assertEqual(totals["version"]["changed"], 0)

    def test_primary(self):
        self.assertEqual(self.score["draws"], DRAWS)
        self.assertEqual(self.score["q"], .05/6)
        for si, split in enumerate(SPLITS):
            p = self.score["panels"][split]
            n = self.fit["panels"][split]["clients"]
            counts = np.random.default_rng([SEED, si]).multinomial(n, np.full(n, 1/n), DRAWS)
            for method, ref in PAIRS:
                c = p["comparisons"][method+"_over_"+ref]
                d = np.array(c["sources"])
                gain = p["curves"][ref][MAIN-1]["brier"]-p["curves"][method][MAIN-1]["brier"]
                self.assertAlmostEqual(d.mean(), gain)
                self.assertAlmostEqual(d.mean(), c["gain"])
                self.assertAlmostEqual(d.mean(), np.mean(c["per_order"]))
                self.assertEqual((d > 0).sum(), c["wins"])
                self.assertEqual(d.min(), c["worst"])
                self.assertAlmostEqual(np.quantile(counts@d/n, Q), c["lower"])
                self.assertEqual(c["passed"], gain >= .001 and c["wins"] > n/2 and c["lower"] > 0)
