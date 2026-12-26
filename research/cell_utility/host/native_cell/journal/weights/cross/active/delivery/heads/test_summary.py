"""Reconcile native costs, the fixed-tree reference, and the second support proof."""
import json
from pathlib import Path
import unittest

from .verify import verify

HERE = Path(__file__).parent


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_text())

    def test_table_price(self):
        other = verify()
        result = self.data["optimization"]["price_table"]["achieved"]
        self.assertEqual(other["price"], result["errors"]+result["reads"])
        self.assertEqual(other["errors"], result["errors"])
        self.assertEqual(other["demos"], result["demos"])

    def test_old_tree(self):
        curve = json.loads((HERE.parent/"curve.json").read_text())["6"]["horizons"]["7"]
        for label, entry in (("price", curve["segments"][0]), ("action", curve["segments"][-1])):
            ref = self.data["fixed"][label]
            for field in ("errors", "reads", "demos"):
                self.assertEqual(entry[field], ref["unrestricted"][field])
            info = entry["models"]
            for short, long in (("rep", "representative"), ("table", "table")):
                row = ref["restrictions"][long]
                self.assertEqual(row["loss"], info["total"][short+"_errors"])
                self.assertEqual(row["strict"], info["worlds"][short])
                self.assertEqual(row["free"], info["worlds"][short+"_free"])
            mixed = ref["restrictions"]["mixed"]
            self.assertEqual(mixed, dict(strict=120, free=120, loss=entry["errors"]))

    def test_calls(self):
        for key, report in self.data["optimization"].items():
            choice = self.data["aliases"].get(key, key)
            run = self.data["runs"][choice]
            stats = report["audit"]
            self.assertEqual(run["lesson"]["worlds"], 120)
            self.assertLessEqual(run["lesson"]["worst_demos"], 7)
            self.assertEqual(run["service"]["done"], 4920)
            self.assertEqual(run["native"]["query_n"], 4920)
            self.assertEqual(run["native"]["support_n"], stats["demos"])
            self.assertEqual(run["model"]["weights"], 120*74)
            self.assertEqual(run["native"]["load_sent"], 120*1024)
            self.assertEqual(run["native"]["load_received"], 120*2)
            self.assertEqual(run["lesson"]["demos"], stats["demos"])
            self.assertEqual(run["lesson"]["reads"], stats["reads"])
            self.assertEqual(run["service"]["reads"], 4920+stats["errors"])
            self.assertEqual(run["chosen"], report["methods"])
            for metric in ("reads", "errors", "demos"):
                self.assertEqual(stats[metric], report["achieved"][metric])


if __name__ == "__main__":
    unittest.main()
