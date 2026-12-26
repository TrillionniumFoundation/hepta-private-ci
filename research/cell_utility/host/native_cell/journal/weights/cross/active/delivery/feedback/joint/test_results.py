import json
from pathlib import Path
import unittest

from .audit import LABELS, saved, summarize


BASE = Path(__file__).parent


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.prior = saved()
        cls.audit = json.loads((BASE/"audit.json").read_text())
        cls.ranks = json.loads((BASE/"certificate.json").read_text())

    def test_joint_range(self):
        forms = self.ranks
        for k, row in forms.items():
            n = row["last"]-row["first"]+1
            self.assertEqual(n, row["states"])
            self.assertEqual(row["bits"], (n-1).bit_length())
            self.assertEqual(row["bytes"], ((n-1).bit_length()+7)//8)
        self.assertLess(forms["joint_delivery"]["last"] >> 8, forms["update"]["first"])
        self.assertLess(forms["joint_receipt"]["last"] >> 8, forms["confirmed"]["first"])
        self.assertEqual(forms["confirmed"]["last"]+1, 255 << 8)
        self.assertEqual(sum(row["states"] for row in forms.values()), 29496960)

    def test_charges(self):
        for k, value in summarize(self.data, self.prior).items():
            self.assertEqual(self.audit[k], value)
        self.assertEqual(self.audit["work"], dict(batches=495, full=495, deny=330, missing=330,
                                                  revoke=246))
        self.assertEqual(self.audit["totals"]["split"]-self.audit["totals"]["joint"], 2*7920-25)
        for mode in ("split", "joint"):
            self.assertEqual(self.audit["charges"][mode]["first"]["lost"], 48)
            self.assertEqual(self.audit["charges"][mode]["lost_retry"]["n"], 48)

    def test_net_and_counterexample(self):
        measures = self.audit["measures"]
        common = self.audit["geometry"]["proof_B"]+6*495
        for k in LABELS:
            m = measures[k]
            self.assertEqual(m["octets"]+common, m["joint_first"])
            self.assertEqual(m["joint_recovery"], 65)
            self.assertEqual(m["split_first"], m["joint_first"])
        reference = measures["D"]["joint_first"]
        full = measures["full"]["joint_first"]
        self.assertEqual(reference-full, 36)
        self.assertLess(reference, full+self.audit["charges"]["joint"]["extra"]["B"])
        self.assertLess(reference-495, full)
        self.assertEqual(measures["deny"], measures["missing"])
