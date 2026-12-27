from hashlib import sha256
import json
from pathlib import Path
import unittest

from . import study


class PrecisionReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())

    def test_input_and_timing_receipts(self):
        data = self.data
        for name, digest in data["sources"].items():
            self.assertEqual(sha256((study.HERE/name).read_bytes()).hexdigest(), digest)
        source = json.loads((study.HERE.parent/"factor/results.json").read_bytes())
        for key in ("features", "release", "train", "test", "basis", "width", "classes"):
            self.assertEqual(data[key], source[key])
        self.assertTrue(all(t["num_threads"] == 1 for t in data["environment"]["threads"]))
        self.assertEqual(data["state_bytes"], dict(factor32=769*769*4, weights32=769*150*4,
                                                   codes8=769*150, scales32=4*150,
                                                   gram64=769*769*8, rhs64=769*150*8,
                                                   refined64=769*150*8))
        self.assertEqual(tuple(p["step"] for p in data["checkpoints"]), study.STEPS)
        for key in ("edit_ms", "cache_ms"):
            clocks = [p[key] for p in data["checkpoints"]]
            self.assertEqual(clocks[0], 0.)
            self.assertTrue(all(later > earlier for earlier, later in zip(clocks, clocks[1:])))

    def test_all_actions_and_tiers_reconcile(self):
        data = self.data
        for record in data["checkpoints"]:
            self.assertEqual(record["refined_actions_different"], 0)
            self.assertLess(record["max_readout_error"], record["float32_bound"])
            self.assertLess(record["max_refined_error"], record["refined_bound"])
            for key in study.SERVERS:
                trial = record["modes"][key]
                self.assertEqual(trial["plain"]["rows"], data["test"])
                self.assertEqual(trial["plain"]["different"], 0)
                drift = trial["blind"]
                self.assertEqual(drift["changed"]+drift["missed"],
                                 record["reference_changed"]+drift["spurious"])
                pending = data["test"]
                for stage in ("checked", "retry", "direct"):
                    gate = trial[stage]
                    self.assertEqual(gate["different"], 0)
                    self.assertEqual(gate["rows"], pending)
                    self.assertLessEqual(0, gate["served"])
                    pending -= gate["served"]
                    self.assertGreaterEqual(pending, 0)
                self.assertEqual(pending, trial["abstain"])
        self.assertEqual(data["summary"], study.summary(data["checkpoints"]))

    def test_preserve_unprotected_failures(self):
        by_step = {r["step"]: r for r in self.data["checkpoints"]}
        self.assertEqual(by_step[100]["modes"]["float32"]["blind"]["missed"], 1)
        self.assertEqual(by_step[512]["modes"]["int8"]["blind"]["different"], 54)
        self.assertEqual(by_step[512]["modes"]["int8"]["blind"]["spurious"], 50)
        self.assertEqual(by_step[512]["modes"]["int8"]["blind"]["missed"], 25)
        for mode in self.data["summary"].values():
            self.assertEqual(mode["max_false_certificate"], 0)
            self.assertEqual(mode["max_abstain"], 6)
