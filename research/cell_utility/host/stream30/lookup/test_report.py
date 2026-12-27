"""Published-cost arithmetic only. Does not require the SDK or the reference matrices."""
from itertools import product
from pathlib import Path
from unittest import TestCase
import json


class Summary(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(Path(__file__).with_name("results.json").read_text())

    def test_all_operators(self):
        r = self.record
        self.assertEqual(r["runners"], 3078)
        self.assertEqual(r["withdrawn"], 7)
        self.assertEqual(r["measured"], 3072)
        expected = {"_".join(map(str, args)) for args in product(
            (32768, 1048576), (1, 6), (0, 12), (0, 1))}
        self.assertEqual(set(r["panel"]), expected)
        total = 0
        for k, group in r["panel"].items():
            n, sites, delay, rep = map(int, k.split("_"))
            self.assertEqual(set(group), set("GLUFRCBX"))
            for mode, data in group.items():
                c = data["counts"]
                total += c["accepted"]
                self.assertEqual(c["accepted"], 24)
                self.assertEqual(c["reads"], sum(c.get(p, 0) for p in ("direct", "warm", "spec", "lazy")))
                self.assertEqual(c["row_bytes"], (n+1)*8*c["reads"])
                self.assertEqual(c.get("hits", 0)+c.get("lazy", 0)+c.get("direct", 0), 24)
                self.assertEqual(c.get("spec", 0), c.get("unused", 0)+c.get("taken", 0))
                self.assertLessEqual(c.get("early", 0), c.get("taken", 0))
                self.assertLessEqual(c.get("peak", 0), 6*sites if mode == "U" else 6)
                if mode == "U":
                    self.assertEqual(c["warm"], 6 if sites == 1 else 72)
                if mode == "G":
                    self.assertEqual(c["direct"], 24)
                self.assertEqual(sum(c.get(op, 0) for op in ("warm", "lazy", "spec")),
                                 sum(c.get(op, 0) for op in ("evicted", "obsolete", "withdrawn")))
                self.assertGreater(data["wall"], data["service"])
                self.assertGreater(data["service"], data["switched"])
        self.assertEqual(total, 3072)

    def test_messages_and_withdrawal(self):
        for k, group in self.record["panel"].items():
            for mode, data in group.items():
                expected = dict(issue=24, demand=24, open=1, close=1)
                if k.split("_")[1] == "6":
                    expected["epoch"] = 1
                if mode in "FRCBX":
                    expected["propose"] = 24
                self.assertEqual(expected, {name: line[0] for name, line in data["messages"].items()})
                for count, sent, received, elapsed in data["messages"].values():
                    self.assertGreater(sent, count)
                    self.assertGreater(received, count)
                    self.assertGreater(elapsed, 0)
        c = self.record["control"]
        self.assertEqual(c["messages"]["demand"][0], 3)
        for field in ("accepted", "replayed", "stopped", "invalidated", "spec", "unused", "direct"):
            self.assertEqual(c["counts"][field], 1)
