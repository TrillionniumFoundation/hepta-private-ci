import unittest
from ..direct_flight.simulator import digest
from .run import lock
from .report import read
from .experiment import NAMES, PAIRS


class PublishedExchange(unittest.TestCase):
    def test_split(self):
        saved = read("selection")
        self.assertEqual(saved["source"], lock())
        data = saved["observed"]
        self.assertEqual(len(data["panels"]), 17)
        self.assertEqual(data["setup"]["calls"], 252)
        for row in data["panels"]:
            self.assertEqual(set(row["policies"]), set(NAMES))
            self.assertEqual(len(row["widths"]), 12)
            for name, (a, b) in PAIRS.items():
                first, second = row["policies"][name][:2]
                self.assertEqual(first, [a]*12)
                self.assertEqual(second, [b]*12)

    def test_overlap(self):
        out = read("results")
        info = out["overlap"]
        from .repair import lock as repair_lock
        self.assertTrue(out["original_reproduced"])
        self.assertEqual(out["repair"], repair_lock())
        self.assertEqual(info["signature_conflicts"], 0)
        self.assertEqual(info["independent_checks"], 4608)
        self.assertEqual(info["new_objects"], 4608)
        self.assertEqual(info["calls"], info["raw_keys"])
        self.assertEqual(info["calls"], 12*(252+128*2+128))
        self.assertEqual(info["old_direct_key_overlap"], 0)
        self.assertEqual(info["old_transfer_key_overlap"], 1536)
        self.assertEqual(info["old_profile0_refresh_overlap"], 1536)
        self.assertEqual(info["exposure"]["training_t"]["shared_transfer"], info["transfer_legs"])
        for family in info["exposure"].values():
            support = family["direct_support"]
            self.assertEqual(support["exposed_profiles"]+support["missing_profiles"], info["direct_profiles"])
            self.assertLessEqual(family["shared_direct"], info["direct_legs"])
            self.assertLessEqual(family["shared_transfer"], info["transfer_legs"])

    def test_totals(self):
        saved = read("selection")
        out = read("results")
        self.assertEqual(out["source"], lock())
        self.assertEqual(out["selection"], digest(saved))
        ex = out["experiment"]
        for observed, scored in zip(saved["observed"]["panels"], ex["rows"], strict=True):
            for name, values in scored.items():
                wire = observed["policies"][name][2]
                self.assertEqual(values[1], values[0]*10000-4860000-wire)
                self.assertGreaterEqual(values[2], values[3])
                self.assertEqual(sum(values[-1])-4863080, values[1])
        for k, diff in ex["contrasts"].items():
            vals = [row["k2_24"][1]-row[k][1] for row in ex["rows"][1:]]
            self.assertEqual(diff["mean"], sum(diff["dates"]))
            self.assertEqual(diff["mean"], sum(vals)/16)
            self.assertEqual(diff["minimum"], min(vals))
            self.assertEqual(diff["maximum"], max(vals))
            self.assertEqual(diff["worst_omission"], diff["mean"]-max(diff["dates"]))
