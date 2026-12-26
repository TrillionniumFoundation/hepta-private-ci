"""Check identities in the published aggregates without opening any SGD examples."""
import json
import unittest


from .fit import HERE, program
from .links import ARMS, traffic
from .samples import EVAL, ROUNDS, SOURCES


class TestResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = json.loads((HERE/"training.json").read_text())
        cls.out = json.loads((HERE/"results.json").read_text())

    def test_lock_and_sizes(self):
        self.assertEqual(self.frozen["weights"], self.out["training"])
        self.assertEqual(program(), self.frozen["program"])
        self.assertEqual(self.frozen["training_dialogues"],
                         self.frozen["split"]["donor_distinct"] + 16*SOURCES)
        self.assertEqual(self.out["dialogues"], SOURCES * EVAL)
        self.assertGreater(self.out["steps"], self.out["calls"])
        self.assertGreater(self.out["calls"], 0)

    def test_invariants(self):
        panels = self.out["metrics"]
        for k, table in panels.items():
            self.assertEqual(set(table), set(ARMS))
            for a, metric in table.items():
                self.assertEqual(traffic(int(k), a), self.frozen["traffic"][k][a])
                self.assertTrue(0 <= metric["brier"] <= 1 and 0 <= metric["hit"] <= 1)
                self.assertGreaterEqual(metric["worst_receiver_brier"], metric["brier"] - 1e-12)
            for a in ("fixed", "local", "dedup"):
                self.assertAlmostEqual(table[a]["brier"], panels["26"][a]["brier"])
            self.assertAlmostEqual(table["dedup"]["brier"], panels["26"]["joint"]["brier"])
            self.assertEqual(table["identity"]["topology"]["same_edge"], .5 if k == "26" else 1.)
            self.assertAlmostEqual(table["joint"]["topology"]["effective_addresses"],
                                   table["permuted"]["topology"]["effective_addresses"])
        self.assertAlmostEqual(panels["52"]["copies"]["brier"], panels["104"]["copies"]["brier"])
        self.assertAlmostEqual(panels["26"]["joint"]["brier"], panels["26"]["copies"]["brier"])

    def test_paired_contrasts(self):
        metrics, paired = self.out["metrics"], self.out["joint_104_vs"]
        candidate = metrics["104"]["joint"]["brier"]
        for key, row in paired.items():
            prior = metrics[key[6:]]["joint"] if key.startswith("joint_") else metrics["104"][key]
            gain = prior["brier"] - candidate
            self.assertAlmostEqual(gain, row["gain"])
            x = row["source_gains"]
            self.assertAlmostEqual(sum(x)/SOURCES, gain)
            self.assertEqual(row["wins"], sum(v > 0 for v in x))
            self.assertAlmostEqual(min(x), row["worst"])
            self.assertLessEqual(row["rounds_better"], ROUNDS)
            self.assertEqual(row["passed"], gain >= .001 and row["wins"] >= 14 and row["lower_01"] > 0)
        g = self.out["gates"]
        self.assertEqual(g["growth"], paired["joint_26"]["passed"])
        self.assertEqual(g["selection"], all(paired[k]["passed"] for k in ("random", "permuted", "fixed", "local")))
        lo = metrics["26"]["joint"]["topology"]["same_edge"]
        hi = metrics["104"]["joint"]["topology"]["same_edge"]
        self.assertEqual(g["clustering"], hi > lo and hi >= .2)
