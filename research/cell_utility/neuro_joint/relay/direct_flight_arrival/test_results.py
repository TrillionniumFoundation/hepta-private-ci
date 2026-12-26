import unittest
from ..direct_flight.simulator import digest
from .compare import summarize
from .run import lock
from .report import read
from .rollout import FIELDS, NAMES, ORDERS, SEEDS


class PublishedArrival(unittest.TestCase):
    def test_placements(self):
        saved = read("selection")
        self.assertEqual(saved["source"], lock())
        obs = saved["observed"]
        self.assertEqual(obs["seeds"], list(SEEDS))
        self.assertEqual(obs["orders"], list(ORDERS))
        self.assertEqual(len(set(obs["order_digests"])), 17)
        for order in obs["panels"]:
            self.assertEqual(len(order), 4)
            for row in order:
                self.assertEqual(set(row["policies"]), set(NAMES))
                self.assertEqual(len(row["widths"]), 12)
                for name, raw in row["policies"].items():
                    policy = dict(zip(FIELDS, raw, strict=True))
                    self.assertEqual(len(policy["second"]), 12)
                    if name == "private":
                        self.assertEqual(policy["wire"], 3080)
                    elif name in ("daily", "lag"):
                        self.assertEqual(policy["first"], policy["second"])
                    elif name in ("fresh", "delayed"):
                        self.assertEqual(policy["first"], [4]*12)

    def test_totals(self):
        saved = read("selection")
        out = read("results")
        self.assertEqual(out["source"], lock())
        self.assertEqual(out["selection"], digest(saved))
        ex = out["experiment"]
        for observed, scored in zip(saved["observed"]["panels"], ex["rows"], strict=True):
            for obs, row in zip(observed, scored, strict=True):
                for name, record in row.items():
                    wire = obs["policies"][name][2]
                    self.assertEqual(record[1], record[0]*10000-4860000-wire)
                    self.assertGreaterEqual(record[2], record[3])
                    self.assertEqual(len(record[-1]), 12)
                    self.assertEqual(sum(record[-1])-4863080, record[1])
        for name in ("daily", "fresh"):
            for k, diff in ex["margins"][name].items():
                self.assertEqual(diff, summarize(ex["rows"], name, k))
                self.assertEqual(diff["mean"], sum(diff["cases"])/16)
                self.assertGreaterEqual(diff["minimum"], diff["worst_single"])
