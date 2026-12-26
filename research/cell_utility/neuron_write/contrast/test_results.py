from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase


HERE = Path(__file__).parent


class PublishedContrast(TestCase):
    def setUp(self):
        self.r = json.loads((HERE/"results.json").read_bytes())
        self.fit = json.loads((HERE/"fit_time.json").read_bytes())
        self.raw = self.r["raw"]

    def test_seal(self):
        r = self.r
        raw = (HERE/"sealed.json").read_bytes()
        self.assertEqual(r["seal"],sha256(raw).hexdigest())
        self.assertEqual(r["seed_hex"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(r["post_gate"],{k:k if v["accepted"] else "original"
                         for k,v in json.loads(raw)["methods"].items()})
        self.assertTrue(r["restored"])
        self.assertEqual((r["new_tasks"],r["adoptions"]),(0,0))

    def test_panel(self):
        self.assertEqual(len(set(self.r["prefixes"])),48)
        for name,x in self.raw.items():
            v = x["transfer"]
            self.assertEqual(v["hits"],sum(v["per_task"]))
            self.assertEqual(v["hits"],sum(v["per_prefix"]))
            for k in ("near","old_near","old_normal"):
                self.assertEqual(288-x[k]["kept"],sum(x[k]["changed_by_prompt"]))
            self.assertEqual(x["wiki"]["count"],384)
        self.assertLess(max(v for group in self.r["cache_errors"].values()
                                for v in group.values()),.005)

    def test_criteria(self):
        med = self.fit["median"]
        ours = self.raw["both"]
        gates = dict(hit=ours["transfer"]["hits"]>=216,dev=self.r["post_gate"]["both"]=="both",
                     locality=ours["near"]["kl"]<self.raw["interval"]["near"]["kl"],
                     speed=med["both"]["cpu_ms"]<med["cold"]["cpu_ms"])
        for name in ("near","wiki"):
            k = ours[name]
            gates[name] = k["kept"]>=.95*k["count"] and k["kl"]<=.005
        self.assertEqual(gates,self.r["gates"])
        self.assertEqual({k for k,v in gates.items() if not v},{"near","hit"})
        self.assertEqual(all(gates.values()),self.r["passed"])
