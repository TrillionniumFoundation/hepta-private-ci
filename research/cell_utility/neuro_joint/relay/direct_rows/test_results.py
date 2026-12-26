import json
from unittest import TestCase

from .codec import KINDS
from .lock import HERE
from .run import overview


class Audit(TestCase):
    def test_receipts(self):
        data = json.loads((HERE/"results.json").read_text())
        self.assertEqual(data["source"],json.loads((HERE/"source.json").read_text()))
        ref = json.loads((HERE/"../direct_shards/frozen.json").read_text())["panels"]
        first = json.loads((HERE/"../direct_blocks/frozen.json").read_text())["panels"]
        panels = data["panels"]
        self.assertEqual(set(panels),set(ref))
        for key,p in panels.items():
            self.assertEqual(len(p["owners"]),7)
            self.assertEqual(p["total"]["bitmap"],ref[key]["bytes"]["raw"])
            self.assertEqual(p["average"],ref[key]["bytes"]["model"])
            self.assertEqual(p["cap"],sum(min(v["lengths"].values()) for v in p["owners"]))
            self.assertLessEqual(p["cap"],min(p["total"].values()))
            for v in p["owners"]:
                self.assertEqual(v["choice"],min((k for k in KINDS if k in v["lengths"]),
                                                   key=v["lengths"].get))
            for name,f in p["limits"].items():
                prior = first[key][name]
                r = prior["plan"]["exchange"]
                for mode,minimum,divisor in (("standalone","minimum",1),("path","path_minimum",3)):
                    steps = (p["cap"]-f[minimum])//(divisor*r)
                    self.assertEqual(f[mode],steps if steps>=0 else None)
                    self.assertEqual(f[minimum],prior["plan"][minimum])
                self.assertEqual(f["first_fits"],prior["fresh"][0][0]<=p["cap"])
                self.assertEqual(f["cached_fits"],sum(prior["cached_bytes"])<=p["cap"])
                feasible = "strict" in prior and sum(z[0] for z in prior["strict"])<=p["cap"]
                self.assertEqual(f["strict_fits"],feasible)
        self.assertEqual(data["all_arms"],overview(panels))
        self.assertEqual(data["mixtures"],overview({k:v for k,v in panels.items() if k.endswith("_pair")}))

    def test_clocks(self):
        data = json.loads((HERE/"timing.json").read_text())
        self.assertEqual(len(data["panels"]),24)
        for p in data["panels"].values():
            self.assertEqual(len(p["owners"]),7)
            for remote in p["owners"]:
                enc,dec = remote["encode"],remote["decode"]
                self.assertEqual(set(enc)-{"selection"},set(dec))
                self.assertGreaterEqual(enc["selection"],enc["bitmap_z"]+enc.get("ray_z",0))
