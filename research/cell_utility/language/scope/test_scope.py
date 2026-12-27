import json
from pathlib import Path
import unittest

from ..intent import norm
from .study import masks,additional


class Scope(unittest.TestCase):
    def test_directions(self):
        self.assertTrue(masks("do not ever cancel")["L2"])
        self.assertFalse(masks("do not ever ever cancel")["L2"])
        self.assertTrue(masks("do not ever ever cancel")["L4"])
        self.assertFalse(masks("cancel actually no")["L6"])
        self.assertTrue(masks("cancel actually no")["last"])
        self.assertTrue(masks("the ticket cannot be found")["L2"])
        self.assertFalse(masks("can you change this")["L2"])

    def test_gap_matrix(self):
        texts = additional()
        self.assertEqual(len(set(map(norm,texts))),40)
        for d in texts[:12]:
            self.assertTrue(masks(d)["L6"])
        for d in texts[12:]:
            self.assertFalse(masks(d)["L6"])
        self.assertTrue(all(masks(d)["last"] for d in texts))

    def test_caution(self):
        x = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((x["probes"],x["distinct_normalized"],x["matches_evaluation"]),(108,108,0))
        for k,o in x["arms"].items():
            if k=="oracle":
                continue
            self.assertEqual(o["wrong_cancel"]+o["wrong_address"]+o["refusal_effects"],0)
            p = o["probe"]
            self.assertEqual(sum(p["gap"]+p["suffix"]),p["extra_changes"])
            self.assertEqual(o["primary_pass"],o["granted"]>=85 and
                             p["denied_changes"]==p["prohibitions"]["mutations"]==0)
