from hashlib import sha256
import json
import unittest

import numpy as np

from . import study, wire


class SparseReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())

    def test_sources_and_every_step(self):
        data = self.data
        for file, expected in data["sources"].items():
            self.assertEqual(sha256((study.HERE/file).read_bytes()).hexdigest(), expected)
        before = json.loads((study.HERE.parent/"results.json").read_bytes())
        for key in ("release", "features", "basis", "train", "test", "classes", "width"):
            self.assertEqual(data[key], before[key])
        self.assertEqual(data["check"]["exact_steps"], 512)
        self.assertTrue(data["timing"]["identical_decisions"])
        self.assertTrue(all(t["num_threads"] == 1 for t in data["environment"]["threads"]))
        for row, reference in zip(data["checkpoints"], before["checkpoints"], strict=True):
            self.assertEqual(row["step"], reference["step"])
            for mode in ("query_f32", "query_i8"):
                checks = row["modes"][mode]
                for key, value in reference["modes"][mode]["all"].items():
                    self.assertEqual(checks[key], value)
                self.assertEqual(checks["rows"], 4500)
                self.assertEqual((checks["different"], checks["abstain"], checks["outside"]), (0, 0, 0))
                self.assertFalse(checks["full"])

    def test_fixed_frame_costs(self):
        c = self.data["check"]
        self.assertEqual(c["ledger_bytes"], 15000*33)
        self.assertEqual(c["header_only_bytes"], wire.HEADER.size*512)
        self.assertEqual(c["traffic"]["dense"]["total"], (wire.HEADER.size+769*8)*512)
        self.assertEqual((c["traffic"]["sparse"]["total"]-c["header_only_bytes"]) % 10, 0.)
        self.assertEqual(c["gram_elements"]["dense"], 769**2*512)
        self.assertLess(c["gram_elements"]["sparse"], c["gram_elements"]["dense"])
        self.assertLess(c["traffic"]["sparse"]["total"], c["traffic"]["dense"]["total"])

    def test_timing_schedule_and_work(self):
        timing = self.data["timing"]
        rng = np.random.default_rng(150515)
        self.assertEqual(timing["seed"], 150515)
        self.assertEqual(timing["orders"], [rng.permutation(study.MODES).tolist() for _ in range(5)])
        self.assertEqual(self.data["comparison"], study.compare(timing))
        for mode in study.MODES:
            samples = timing["sample_ms"][mode]
            self.assertEqual(len(samples), 5)
            for row in [*samples, timing["warmup_ms"][mode]]:
                stats = row["stages_ms"]
                self.assertGreater(row["wall"], row["setup"]+stats["event"]["total"]+
                                   stats["checkpoint"]["total"])
                self.assertGreater(stats["event"]["total"], sum(stats[k]["total"] for k in
                                                                ("parse", "cache", "edit", "encode")))
            for key, totals in timing["steady_ms"][mode].items():
                self.assertEqual(totals["n"], 5*(12 if key == "checkpoint" else 512))
                self.assertAlmostEqual(totals["total"], sum(s["stages_ms"][key]["total"] for s in samples))
                self.assertEqual(totals["worst"], max(s["stages_ms"][key]["worst"] for s in samples))
                numbers = [totals[k] for k in ("median", "p95", "p99", "worst")]
                self.assertGreater(numbers[0], 0.)
                self.assertEqual(numbers, sorted(numbers))
