"""Offline verification of the two collected CPU jobs against the local files."""
import hashlib
import json
from pathlib import Path
import unittest

from build_cloud import build

HERE = Path(__file__).resolve().parent


class CloudReceipts(unittest.TestCase):
    def compare(self, cloud, local):
        self.assertIs(type(cloud), type(local))
        if isinstance(local, dict):
            self.assertEqual(cloud.keys(), local.keys())
            return max((self.compare(cloud[k], v) for k, v in local.items()), default=0.)
        if isinstance(local, list):
            self.assertEqual(len(cloud), len(local))
            return max((self.compare(c, v) for c, v in zip(cloud, local, strict=True)), default=0.)
        if isinstance(local, float):
            delta = abs(cloud - local)
            self.assertLess(delta, 1.e-11)
            return delta
        self.assertEqual(cloud, local)
        return 0.

    def test_cloud_results(self):
        runs = json.loads((HERE / "cloud.json").read_text())
        for key, name, provider in (("robust9col", "robust", "colab"),
                                    ("transfer9kag", "transfer", "kaggle")):
            with self.subTest(task=name):
                log = runs[key]["log"]
                source = hashlib.sha256(build(name).encode("utf8")).hexdigest()
                self.assertEqual(log[0]["source_sha256"], source)
                self.assertEqual(log[0]["provider"], provider)
                self.assertEqual(log[0]["accelerator"], "cpu")
                self.assertEqual(log[0]["request_id"], f"ndu-omni-{provider}-cpu-{source[:24]}")
                self.assertEqual(log[-3]["step"], "collect")
                self.assertEqual(log[-3]["state"], "COLLECTED")
                self.assertIs(log[-2]["compute_succeeded"], True)
                if provider == "colab":
                    self.assertEqual(log[-2]["release"], "confirmed")
                result = runs[key]["result"].encode("utf8")
                self.assertEqual(len(result), log[-1]["result_bytes"])
                self.assertEqual(hashlib.sha256(result).hexdigest(), log[-1]["result_sha256"])
                local = json.loads((HERE / (name + "_results.json")).read_text())
                self.compare(json.loads(result), local)


if __name__ == "__main__":
    unittest.main()
