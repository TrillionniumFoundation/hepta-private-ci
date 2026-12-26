from itertools import product
import json
from pathlib import Path
import unittest

from .audit import (MAX_SYMBOLS, conditional, decode_witness, octets, population,
                    read, summarize, witness)


class Exact(unittest.TestCase):
    def test_marginal_width(self):
        cases = conditional()
        for shape, bits in (("header", 23), ("receipt", 8), ("matched_receipt", 2),
                            ("long_receipt", 17), ("q24", 120)):
            c = cases[shape]
            self.assertTrue(2**(bits-1) < c["states"] <= 2**bits)
            self.assertEqual((c["bits"], c["octets"]), (bits, (bits+7)//8))

    def test_shape_support(self):
        self.assertLess(MAX_SYMBOLS+65*66//2, 1 << 16)
        for s in range(1, 66):
            self.assertEqual(sum(population(s-1, m-1) for m in range(1, s+1)), 3**(s-1))
            for m in range(1, s+1):
                for y in ([0]*(m-1)+[1]*(s-m)+[0], [2]*(s-m)+[0]*m):
                    encoded = witness(y)
                    self.assertEqual(len(encoded), 2+octets(population(s-1, m-1)))
                    self.assertEqual(decode_witness(encoded), y)

    def test_short_bijection(self):
        for s in range(1, 10):
            words = set()
            for prefix in product(range(3), repeat=s-1):
                symbols = [*prefix, 0]
                encoded = witness(symbols)
                self.assertEqual(decode_witness(encoded), symbols)
                words.add(encoded)
            self.assertEqual(len(words), 3**(s-1))
        for raw in (b"", b"\x00\x00", witness([0])+b"\0", witness([1, 0])[:-1]+b"\2"):
            with self.assertRaises(ValueError):
                decode_witness(raw)


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live, cls.old = read()
        cls.report = json.loads(Path(__file__).with_name("audit.json").read_text())

    def test_exact_accounting(self):
        for k, v in summarize(self.live, self.old).items():
            self.assertEqual(v, self.report[k])
        c = self.report["common"]
        self.assertEqual((c["paired"], c["trials"], c["decisions"]), (5010, 165, 1933))
        for domain, data in self.live["domains"].items():
            lengths = self.report["evidence"][domain]
            self.assertEqual(lengths["symbols"], data["sdk"]["decisions"])
            self.assertEqual(lengths["windows"], data["sdk"]["windows"])
            for name, row in data["arms"].items():
                observed = row["short"]["audit"]["received"]
                self.assertEqual(observed, lengths["symbol_B"]+(6+15*(name != "packed"))*row["tests"])

    def test_retained_checks(self):
        report = self.report
        costs = report["costs"]
        charges = report["common"]
        for side, data in costs.items():
            shared = 9*charges["common_B"] if side == "short" else 0
            wire = sum(x["full_B"] for x in data["arms"].values())-shared+charges[side+"_close_B"]
            self.assertEqual(data["bundle"]["with_close_B"], wire)
        for name in ("four", "blend"):
            u = report["updates"][name]
            self.assertEqual(u["checked"], u["added"])
            self.assertEqual(u["added"], u["evicted"]+u["cleared"]+8)
        for name, original in costs["old"]["arms"].items():
            reduced = costs["short"]["arms"][name]
            self.assertEqual(original["serve_B"]-reduced["serve_B"], 2310)
            self.assertEqual(original["ack_B"]-reduced["ack_B"], 990)
            self.assertEqual(original["native_B"], reduced["native_B"])

    def test_negative_results(self):
        rows = self.report["costs"]["short"]["arms"]
        best = lambda scope, key: min(rows[k][key] for k in scope)
        gap = lambda row, key: rows["blend"][key]-row
        price = "application_B"
        self.assertEqual(gap(best(("gpt", "claude", "o4"), price), price), 204)
        self.assertEqual(gap(best(("fixed", "packed", "four", "all"), price), price), 233)
        self.assertEqual(rows["equal"]["payload_B"]-rows["blend"]["payload_B"], 1)
        self.assertEqual(rows["blend"]["registration_B"]-rows["equal"]["registration_B"], 192)
        self.assertLess(rows["packed"]["full_B"], rows["fixed"]["full_B"])
