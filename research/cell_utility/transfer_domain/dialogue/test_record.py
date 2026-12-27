import json
import unittest

from .fit import HERE
from .events import root


class ExternalEvaluation(unittest.TestCase):
    def test_unmodified_fit(self):
        lock = json.loads((HERE/"frozen.json").read_bytes())
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(r["training"],root(lock))
        self.assertEqual((len(lock["files"]),len(r["files"])),(127,34))
        self.assertTrue(set(lock["files"].values()).isdisjoint(r["files"].values()))
        self.assertEqual(r["counts"]["seen_histories"],0)
        self.assertEqual(r["counts"]["dialogues"],4201)
        self.assertEqual(r["counts"]["seen_text_ids"],4191)
        for name,record in r["summary"].items():
            self.assertEqual(sum(record[k] for k in ("fp","fn","tp","tn","ties")),
                             r["counts"]["steps"],name)
            self.assertEqual(record["auto_steps"],r["counts"]["positive"])

    def test_contrasts_and_simpler_control(self):
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(len(r["contrasts"]),3)
        m = r["summary"]
        for label,c in r["contrasts"].items():
            left,right = label.split("__")
            for kind in ("brier","hit"):
                self.assertAlmostEqual(c[kind],m[left][kind]-m[right][kind])
            self.assertTrue(c["passed"])
            self.assertLess(c["adjusted"][1],0)
            self.assertEqual(c["delete_file_point_fail"],0)
        self.assertLess(m["reply"]["brier"],m["exact"]["brier"])
        self.assertLess(m["mean"]["brier"],m["loose"]["brier"])
        self.assertGreater(m["parent"]["balanced"],m["exact"]["balanced"])
