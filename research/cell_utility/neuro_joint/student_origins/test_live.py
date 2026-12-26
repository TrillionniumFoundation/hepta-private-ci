from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live, train


class Offline(unittest.TestCase):
    def test_type_mismatch_does_not_copy(self):
        model = {7: {"item_ids": "from_user", "order_id": None, "payment_method_id": "not_seen"}}
        self.assertEqual(live.predict({"from_user": "text"}, 7, model), {})
        self.assertEqual(live.predict({"from_user": ("value",)}, 7, model), {"item_ids": ("value",)})

    def test_frozen_results(self):
        out = json.loads((train.HERE/"results.json").read_bytes())
        self.assertTrue(out["disjoint"])
        for file, stamp in out["sources"].items():
            self.assertEqual(sha256((train.HERE/file).read_bytes()).hexdigest(), stamp)
        for group in out["results"].values():
            for panel in [group["overall"], *group["panels"].values()]:
                scores = panel["scores"]
                amount = F(scores["7"]["exact_mean"])
                self.assertEqual(F(scores["0"]["exact_mean"]), 0)
                subtotal = F(0)
                for i, key in enumerate(train.SOURCES):
                    item = panel["contributions"][key]
                    self.assertEqual(F(item["increment"]), amount - F(scores[str(7 ^ (1 << i))]["exact_mean"]))
                    self.assertEqual(float(F(item["increment"])), item["delta"])
                    subtotal += F(item["shapley"])
                self.assertEqual(subtotal, amount)
                if "exposure" not in panel:
                    continue
                for item in scores.values():
                    self.assertEqual(item["calls"], item["abstained"] + item["covered"])
                    self.assertEqual(item["covered"], item["wrong"] + item["exact"])
                    self.assertEqual(item["users"] + item["missing_users"], 23)
                    self.assertEqual(item["tasks"] + item["missing_tasks"], 33)
                    self.assertLessEqual(item["hits"], item["given"])
                    self.assertLessEqual(item["given"], item["slots"])
                    self.assertLessEqual(item["exact"], panel["exposure"]["calls"]["all_reachable"])
                    self.assertEqual(sum(v["exact"] for v in item["tools"].values()), item["exact"])
