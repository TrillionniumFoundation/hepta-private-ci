"""Check archived receipts without redistributing text or invoking the source repository."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import numpy as np

from . import algebra, study

HERE = Path(__file__).parent


class Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((HERE/"results.json").read_bytes())

    def test_sources_and_split(self):
        data = self.record
        for name, expected in data["sources"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(), expected)
        frozen = json.loads((HERE.parent/"clinc_freeze.json").read_bytes())["identity"]
        self.assertEqual(data["release"], {k: frozen[k] for k in ("data", "domains", "commit")})
        self.assertEqual((data["train"], data["test"], data["removed"]), (15000, 4500, 100))
        self.assertEqual((data["width"], data["classes"]), (769, 150))
        self.assertEqual(data["storage_bytes"]["source_dense"], (769+150)*100*8)
        self.assertEqual(data["storage_bytes"]["source_qr"], data["storage_bytes"]["source_dense"])
        self.assertEqual(data["storage_bytes"]["source_moments"], (769+150)*769*8)
        self.assertTrue(all(t["num_threads"] == 1 for t in data["environment"]["threads"]))

    def test_each_registered_gate(self):
        data = self.record
        self.assertGreater(data["schur_spectrum"]["min"], 0.)
        self.assertLessEqual(data["schur_spectrum"]["max"], 1.+1e-12)
        self.assertEqual(set(data["exact"]), {"history", "subtract", "block", "qr"})
        for name, result in data["exact"].items():
            with self.subTest(name=name):
                self.assertTrue(result["passes"])
                self.assertLess(result["normal_relative"], 1e-8)
                self.assertLess(result["inverse_residual"], 1e-8)
                self.assertLess(result["max_weight_error"], 1e-7)
                self.assertLess(result["max_score_error"], 1e-7)
                self.assertEqual(result["different"], 0)
                self.assertEqual(result["correct"], data["exact"]["history"]["correct"])

    def test_decisions_and_inexact_shortcuts(self):
        data = self.record
        for name, count in (("positive", 10), ("other", 140)):
            columns = data["columns"][name]
            self.assertEqual(columns["columns"], count)
            self.assertEqual(columns["changed"], count)
            self.assertGreater(columns["weight_linf"]["min"], 1e-10)
        for result in [*data["exact"].values(), *data["controls"].values()]:
            groups = result["by_truth"]
            self.assertEqual((groups["positive"]["rows"], groups["other"]["rows"]), (300, 4200))
            for field in ("different", "correct"):
                self.assertEqual(result[field], sum(g[field] for g in groups.values()))
            self.assertLessEqual(result["changed_between_other"], result["different"])
        restricted = data["controls"]["ten_columns"]
        self.assertEqual(restricted["max_weight_error"], data["columns"]["other"]["weight_linf"]["max"])
        self.assertEqual(restricted["different"], 14)
        self.assertEqual(restricted["changed_between_other"], 11)
        self.assertEqual(data["controls"]["rhs_only"]["different"], 22)

    def test_repeated_times(self):
        t = self.record["timings"]
        self.assertEqual(t["seed"], study.SEED)
        rng = np.random.default_rng(study.SEED)
        order = ["history", "subtract", "block", "qr"]
        self.assertEqual(t["orders"], [rng.permutation(order).tolist() for _ in range(11)])
        for name in order:
            samples = t["samples_ms"][name]
            self.assertEqual(len(samples), study.REPEATS)
            self.assertGreater(min(samples), 0)
            self.assertEqual(t["summary_ms"][name], algebra.extrema(samples))
