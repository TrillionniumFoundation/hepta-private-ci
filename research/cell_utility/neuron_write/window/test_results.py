from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase


HERE = Path(__file__).parent


class WindowPanel(TestCase):
    def setUp(self):
        self.r = json.loads((HERE/"results.json").read_bytes())

    def test_lock(self):
        r = self.r
        self.assertEqual(r["seal"],sha256((HERE/"sealed.json").read_bytes()).hexdigest())
        lock = json.loads((HERE/"sealed.json").read_bytes())
        for k,d in lock["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),d)
        self.assertEqual(r["seed_hex"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(lock["methods"]["prototype"]["gate"],lock["methods"]["adam"]["gate"])
        self.assertEqual(len(set(r["prefixes"])),48)
        for name in ("interval","contrast"):
            old = json.loads((HERE.parent/name/"results.json").read_bytes())
            self.assertFalse(set(old["prefixes"])&set(r["prefixes"]))
        self.assertTrue(r["restored"])
        self.assertEqual(r["adoptions"],0)

    def test_specificity(self):
        r = self.r
        k = r["raw"]["prototype"]
        for v in r["raw"].values():
            for group in ("transfer","reword"):
                self.assertEqual(v[group]["hits"],sum(v[group]["by_task"]))
                self.assertEqual(v[group]["hits"],sum(v[group]["by_prefix"]))
        self.assertTrue(r["context"])
        self.assertFalse(r["semantics"])
        self.assertEqual((k["transfer"]["hits"],k["reword"]["hits"]),(268,0))
        self.assertEqual((k["near"]["kept"],k["wiki"]["kept"],k["conflict"]["kept"]),(288,384,20))
        self.assertEqual(r["raw"]["all_tokens"]["transfer"]["hits"],288)
        self.assertLess(max(q for g in r["errors"].values() for q in g.values()),.005)

    def test_cost(self):
        for file in ("times.json","timing.json"):
            t = json.loads((HERE/file).read_bytes())["median"]
            self.assertLess(t["prototype"]["total"]["cpu_ms"],t["adam"]["total"]["cpu_ms"])
        a,b = (self.r["raw"][k] for k in ("prototype","adam"))
        self.assertTrue(all(a[n]["rate"]>=b[n]["rate"] for n in a))
        self.assertTrue(all(a[n]["kl"]<=b[n]["kl"] for n in ("near","wiki","conflict")))
        self.assertTrue(self.r["faster_same_gate"])
