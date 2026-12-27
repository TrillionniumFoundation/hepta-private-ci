import json
from unittest import TestCase
from .run import HERE,lock


class Result(TestCase):
    def test_equal(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(obj["source"],lock())
        ev = obj["evaluation"]
        self.assertFalse(ev["binding"]["hia"]["fallback_used"])
        self.assertFalse(ev["binding"]["hia"]["python_emitter_used"])
        previous = json.loads((HERE.parent/"direct_cancel_exact/results.json").read_bytes())
        self.assertEqual(obj["prior"],previous["prior"])
        for key,row in ev["groups"].items():
            ref = previous["evaluation"]["groups"][key]["total"]
            self.assertEqual(row["n"],ref["offers"])
            self.assertEqual(row["buys"],ref["accept"])
            self.assertEqual(row["fee"],ref["fee"])
            self.assertTrue(row["width_retry"]+row["input_retry"]<=row["n"])
            self.assertTrue(row["retry_buy"]<=row["buys"])
        self.assertEqual(sum(ev["walks"].values()),ev["groups"]["combined"]["n"])
        self.assertEqual(sum(v for k,v in ev["walks"].items() if int(k)>0),ev["groups"]["combined"]["walks"])
        self.assertLessEqual(max(map(int,ev["walks"])),129)
